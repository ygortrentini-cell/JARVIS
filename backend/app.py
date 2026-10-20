import services
from fastapi import FastAPI


def get_app() -> FastAPI:
    ''' App builder. '''
    app = FastAPI()
    services.Router().apply(app)
    return app
