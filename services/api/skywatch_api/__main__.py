import uvicorn

uvicorn.run("skywatch_api.main:app", host="0.0.0.0", port=8000)
