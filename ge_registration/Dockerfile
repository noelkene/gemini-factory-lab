FROM python:3.12-slim
WORKDIR /app
COPY ge_registration/mcp_http_server.py /app/mcp_http_server.py
ARG SPEC_SRC=pod1_intel/prototypes/mock-mcp-generator/specs/sample_lakehouse_analytics.json
COPY ${SPEC_SRC} /app/spec.json
ENV MCP_SPEC_PATH=/app/spec.json
ENV PORT=8080
EXPOSE 8080
CMD ["python3", "/app/mcp_http_server.py"]
