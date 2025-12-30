docker run -d -p 8000:80 -v todo_data:/app/data drozdyukov/todo-service:latest

docker run -d -p 8001:80 -v shorturl_data:/app/data drozdyukov/shorturl-service:latest
