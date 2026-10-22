import os

import httpx


class PRIMAPI:

    _BASE_URL = "https://prim.iledefrance-mobilites.fr/marketplace"

    @staticmethod
    def __get_prim_api_key() -> str:
        api_key = os.getenv("PRIM_API_KEY")

        if not api_key:
            raise ValueError("PRIM_API_KEY is not defined")

        return api_key

    def get_estimated_timetable(self, line_ref: str) -> dict:
        url = f"{self._BASE_URL}/estimated-timetable"

        headers = {
            "Accept": "application/json",
            "apikey": self.__get_prim_api_key(),
        }

        params = {
            "LineRef": line_ref,
        }

        response = httpx.get(
            url,
            headers=headers,
            params=params,
            timeout=30.0,
        )

        response.raise_for_status()

        return response.json()