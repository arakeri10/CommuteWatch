import os


class Config:

    _app_version: str = os.getenv("APP_VERSION", "1.0.0")
    _app_name: str = "CommuteWatch"

    def _get_version(self):
        return self._app_version

    def _get_name(self):
        return self._app_name

    def get_information(self):
        return {"name": self._get_name(), "version": self._get_version()}
