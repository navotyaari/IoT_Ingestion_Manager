import argparse

import uvicorn
from fastapi import FastAPI


def build_app() -> FastAPI:
    app = FastAPI(title="IoT Data Ingestion & Microservice Manager")

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    return app


def main() -> None:
    parser = argparse.ArgumentParser(prog="app")
    parser.add_argument("--config", required=True, help="Path to TOML config file")
    args = parser.parse_args()
    _ = args.config  # TODO(IOT-5.2): use the config path
    uvicorn.run(build_app(), host="0.0.0.0", port=8000)


if __name__ == "__main__":
    main()
