from fastapi import APIRouter, FastAPI


class Router:
    ''' Central router registry.

    * Use `add_router` from any service module to register a new ``APIRouter``.
    * Call `apply(app)` once during application bootstrap to include the routers.
    '''

    # ruff: disable[RUF012]
    _routers: list[APIRouter] = []
    # ruff: enable[RUF012]

    def __init__(self) -> None:
        self.__add_default_routes()

    def __add_default_routes(self):
        r = APIRouter()
        @r.get("/")
        async def root():
            return {"message": "Back-end API is running"}

        @r.get("/alive")
        async def alive():
            return {"message": "alive"}
        self.add_router(r)

    @classmethod
    def add_router(cls, router: APIRouter) -> None:
        ''' Adds a `fastapi.APIRouter` to the global list. '''
        cls._routers.append(router)

    def apply(self, app: FastAPI) -> None:
        ''' Includes every registered router into the given FastAPI *app*. '''
        for r in self._routers:
            app.include_router(r)
