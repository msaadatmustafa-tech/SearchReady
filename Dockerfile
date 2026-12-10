FROM python:3.12-slim
WORKDIR /app
COPY searchready.py release_audit.py ./
USER 65532:65532
ENTRYPOINT ["python", "release_audit.py"]
