"""FastAPI application exposing a Strawberry GraphQL API backed by SQLModel."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import AsyncGenerator, Callable, List, Optional

from fastapi import FastAPI, Request
from pydantic import EmailStr
from sqlmodel import Field, Session, SQLModel, create_engine, select
import strawberry
from strawberry.exceptions import GraphQLError
from strawberry.experimental.pydantic import input as pydantic_input
from strawberry.experimental.pydantic import type as pydantic_type
from strawberry.fastapi import GraphQLRouter
from strawberry.types import Info


try:  # pragma: no cover - compatibility shim for Pydantic v1/v2
    from pydantic import ConfigDict
except ImportError:  # pragma: no cover
    ConfigDict = None


DATABASE_URL = "sqlite:///./users.db"
engine = create_engine(
    DATABASE_URL, echo=False, connect_args={"check_same_thread": False}
)


class UserBase(SQLModel):
    name: str
    email: EmailStr


class User(UserBase, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)


class UserCreate(UserBase):
    pass


class UserUpdate(SQLModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None


class UserRead(UserBase):
    id: int

    if ConfigDict is not None:
        model_config = ConfigDict(from_attributes=True)
    else:  # pragma: no cover - Pydantic v1 fallback
        class Config:
            orm_mode = True


def _model_dump(model: SQLModel, *, exclude_unset: bool = False) -> dict:
    """Return model data regardless of Pydantic major version."""

    if hasattr(model, "model_dump"):
        return model.model_dump(exclude_unset=exclude_unset)
    return model.dict(exclude_unset=exclude_unset)


def _user_to_read(user: User) -> UserRead:
    if hasattr(UserRead, "model_validate"):
        return UserRead.model_validate(user, from_attributes=True)
    return UserRead.from_orm(user)  # type: ignore[attr-defined]


@pydantic_type(model=UserRead, all_fields=True)
class UserType:
    pass


@pydantic_input(model=UserCreate, all_fields=True)
class UserCreateInput:
    pass


@pydantic_input(model=UserUpdate, all_fields=True)
class UserUpdateInput:
    pass


class UserUpdateNotifier:
    """Async pub/sub helper to feed the GraphQL subscription."""

    def __init__(self) -> None:
        self._subscribers: set[asyncio.Queue[UserRead]] = set()
        self._lock = asyncio.Lock()

    async def subscribe(self) -> asyncio.Queue[UserRead]:
        queue: asyncio.Queue[UserRead] = asyncio.Queue()
        async with self._lock:
            self._subscribers.add(queue)
        return queue

    async def unsubscribe(self, queue: asyncio.Queue[UserRead]) -> None:
        async with self._lock:
            self._subscribers.discard(queue)

    async def publish(self, user: UserRead) -> None:
        async with self._lock:
            subscribers = list(self._subscribers)
        for queue in subscribers:
            await queue.put(user)


notifier = UserUpdateNotifier()

app = FastAPI(title="FastAPI + Strawberry GraphQL", version="0.1.0")


@dataclass
class GraphQLContext:
    request: Request
    session_factory: Callable[[], Session]
    notifier: UserUpdateNotifier

    def get_session(self) -> Session:
        return self.session_factory()


async def get_context(request: Request) -> GraphQLContext:
    return GraphQLContext(
        request=request,
        session_factory=lambda: Session(engine),
        notifier=notifier,
    )


def _to_user_type(user: User) -> UserType:
    return UserType.from_pydantic(_user_to_read(user))


@strawberry.type
class Query:
    @strawberry.field
    def user(self, info: Info, id: int) -> Optional[UserType]:
        with info.context.get_session() as session:
            user = session.get(User, id)
            if user is None:
                return None
            return _to_user_type(user)

    @strawberry.field
    def users(self, info: Info) -> List[UserType]:
        with info.context.get_session() as session:
            statement = select(User)
            users = session.exec(statement).all()
            return [_to_user_type(user) for user in users]


@strawberry.type
class Mutation:
    @strawberry.mutation
    def create_user(self, info: Info, data: UserCreateInput) -> UserType:
        payload = data.to_pydantic()
        user = User(**_model_dump(payload))
        with info.context.get_session() as session:
            session.add(user)
            session.commit()
            session.refresh(user)
        return _to_user_type(user)

    @strawberry.mutation
    async def update_user(self, info: Info, id: int, data: UserUpdateInput) -> UserType:
        payload = data.to_pydantic()
        updates = _model_dump(payload, exclude_unset=True)
        if not updates:
            raise GraphQLError("No fields provided for update.")

        with info.context.get_session() as session:
            user = session.get(User, id)
            if user is None:
                raise GraphQLError("User not found.")

            for field, value in updates.items():
                setattr(user, field, value)

            session.add(user)
            session.commit()
            session.refresh(user)

        user_read = _user_to_read(user)
        await info.context.notifier.publish(user_read)
        return UserType.from_pydantic(user_read)

    @strawberry.mutation
    def delete_user(self, info: Info, id: int) -> bool:
        with info.context.get_session() as session:
            user = session.get(User, id)
            if user is None:
                raise GraphQLError("User not found.")

            session.delete(user)
            session.commit()
        return True


@strawberry.type
class Subscription:
    @strawberry.subscription
    async def user_updates(self, info: Info) -> AsyncGenerator[UserType, None]:
        queue = await info.context.notifier.subscribe()
        try:
            while True:
                user_read = await queue.get()
                yield UserType.from_pydantic(user_read)
        finally:
            await info.context.notifier.unsubscribe(queue)


schema = strawberry.Schema(query=Query, mutation=Mutation, subscription=Subscription)

graphql_app = GraphQLRouter(schema, context_getter=get_context)

app.include_router(graphql_app, prefix="/graphql")


@app.on_event("startup")
def on_startup() -> None:
    SQLModel.metadata.create_all(engine)


@app.get("/")
async def root() -> dict[str, str]:
    return {"message": "FastAPI GraphQL service is running"}
