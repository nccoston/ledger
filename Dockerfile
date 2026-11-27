FROM python:3.12-slim

WORKDIR /srv
COPY app/requirements.txt app/requirements.txt
RUN pip install --no-cache-dir -r app/requirements.txt

# only what the board needs to run: the engine, the story, the tools.
# .dockerignore keeps the docs, the build notes and the tests out.
COPY app app
COPY story story
COPY tools tools
COPY start.sh .

ENV DATA_DIR=/srv/data
EXPOSE 8080

CMD ["./start.sh"]
