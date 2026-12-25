"""Start MarketIQ on the configured Gradio host and port."""

import uvicorn
from pydantic import ValidationError

from marketiq.config import Settings


def main() -> None:
    try:
        settings = Settings()
    except ValidationError as exc:
        fields = ", ".join(str(error["loc"][0]).upper() for error in exc.errors())
        raise SystemExit(f"Check these environment settings: {fields}") from None

    # Gradio reads its own environment variables during import.
    from marketiq.ui import create_app

    uvicorn.run(
        create_app(settings),
        host=settings.gradio_server_name,
        port=settings.gradio_server_port,
    )


if __name__ == "__main__":
    main()
