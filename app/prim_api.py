import os

import httpx


class PRIMUnavailableError(Exception):
    """PRIM could not be reached or answered with an error."""


class PRIMAPI:

    _BASE_URL = "https://prim.iledefrance-mobilites.fr/marketplace"
    _TIMEOUT_SECONDS = 15.0

    @staticmethod
    def __get_prim_api_key() -> str:
        api_key = os.getenv("PRIM_API_KEY")

        if not api_key:
            raise ValueError("PRIM_API_KEY is not defined")

        return api_key

    def _get(self, path: str, line_ref: str) -> dict:
        headers = {
            "Accept": "application/json",
            "apikey": self.__get_prim_api_key(),
        }

        try:
            response = httpx.get(
                f"{self._BASE_URL}/{path}",
                headers=headers,
                params={"LineRef": line_ref},
                timeout=self._TIMEOUT_SECONDS,
            )
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            # ValueError covers a body that is not valid JSON.
            raise PRIMUnavailableError(f"PRIM {path} failed: {error}") from error

    def get_estimated_timetable(self, line_ref: str) -> dict:
        """Next passes of every vehicle on the line (SIRI Estimated Timetable)."""
        return self._get("estimated-timetable", line_ref)

    def get_general_message(self, line_ref: str) -> dict:
        """Traffic messages for the line: incidents, works... (SIRI General Message)."""
        return self._get("general-message", line_ref)
