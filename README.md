# FastAPI GraphQL Example

This project demonstrates how to build a small CRUD-ready GraphQL API on top of [FastAPI](https://fastapi.tiangolo.com/) using the [Strawberry](https://strawberry.rocks/) GraphQL library and [SQLModel](https://sqlmodel.tiangolo.com/). It exposes mutations, queries, and subscriptions for a simple user directory backed by a local SQLite database.

## Features

- 🚀 FastAPI application serving a Strawberry GraphQL schema mounted at `/graphql`.
- 🗄️ SQLite persistence powered by SQLModel models and sessions.
- ✉️ Input validation with Pydantic (including `EmailStr` validation).
- 🔄 Subscription endpoint that pushes user update events to connected clients.
- 🧪 Database schema automatically created on startup via SQLModel metadata.

## Getting started

Use the included VS Code Dev Container for a ready-to-run environment:

1. Install Docker (or another container runtime) and the VS Code Dev Containers extension.
2. Open this folder in VS Code and select `Dev Containers: Reopen in Container` when prompted.
3. Wait for the container build to finish—`pip install -r requirement.txt` runs automatically via the dev container setup.
4. Start the app from the integrated terminal inside the container:

   ```bash
   uvicorn main:app --reload
   ```

5. Open http://localhost:8000/graphql in your browser to use the Strawberry GraphQL IDE. For example, you can run:

   - Mutations, queries, or subscriptions such as:

     ```graphql
     mutation CreateUser($data: UserCreateInput!) {
       createUser(data: $data) {
         id
         name
         email
       }
     }
     ```

     ```json
     {
       "data": {
         "name": "Ada Lovelace",
         "email": "ada@example.com"
       }
     }
     ```

## Project layout

- `.devcontainer/` – VS Code Dev Container definition for a reproducible development environment.
- `main.py` – FastAPI entry point that wires the database, schema, and routes together.
- `README.md` – Project documentation (this file).
- `requirement.txt` – Python dependency list for recreating the environment.

## Development tips

- The SQLite database file (`users.db`) is created automatically in the project root the first time the application runs.
- To inspect or reset the database during development, you can delete `users.db` and restart the server.
- For subscription testing, use a GraphQL client that supports WebSockets (e.g., the Strawberry IDE or GraphiQL with subscriptions enabled).

> 💡 The dev container forwards port 8000 automatically and persists the `users.db` SQLite file inside the workspace, so your local data stays available between restarts unless you delete it manually.
