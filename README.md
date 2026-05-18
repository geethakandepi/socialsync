# SocialSync

Real-time social chat application built with FastAPI, React, MongoDB, JWT auth, and WebSockets.

## Features

- Secure registration and login with bcrypt-hashed passwords
- JWT-protected REST APIs
- One-to-one and group chat over WebSockets
- Public and private groups with admin-managed membership
- MongoDB persistence for users, groups, and message history
- Searchable users and public group discovery

## Project Layout

- `backend/` FastAPI application and MongoDB integration
- `frontend/` React + Vite client
- `docker-compose.yml` Local development stack with MongoDB

## Local Setup

1. Copy the environment templates in `backend/.env.example` and `frontend/.env.example`.
2. Start MongoDB with Docker or your local service.
3. Create a Python 3.14 virtual environment in `backend/`.
4. Install backend dependencies with `pip install -r backend/requirements.txt`.
4. Install frontend dependencies with `npm install` inside `frontend/`.
5. Create `backend/.env` from `backend/.env.example` and `frontend/.env` from `frontend/.env.example`.
6. Run the backend with `uvicorn app.main:app --reload --app-dir backend`.
7. Run the frontend with `npm run dev` inside `frontend/`.

## Docker

Use `docker compose up --build` for a local stack with MongoDB, the API, and the client.

## Run Commands

- Backend:
	- `cd backend`
	- `py -3.14 -m venv .venv`
	- `.\.venv\Scripts\Activate.ps1`
	- `pip install -r requirements.txt`
	- `cd ..`
	- `uvicorn app.main:app --reload --app-dir backend`
- Frontend:
	- `cd frontend`
	- `npm install`
	- `npm run dev`

## Deployment Notes

- Backend: Render or Railway using the FastAPI Dockerfile
- Frontend: Vercel using the Vite app in `frontend/`
- Database: MongoDB Atlas with `MONGO_URI` pointing to the Atlas connection string
