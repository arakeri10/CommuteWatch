import os


class Config:
    _app_version: str = os.getenv("APP_VERSION", "1.0.0")
    _app_name: str = "CommuteWatch"

    _lines_by_mode: dict[str, dict[str, str]] = {
        "rer": {
            "A": "STIF:Line::C01742:",
            "B": "STIF:Line::C01743:",
            "C": "STIF:Line::C01727:",
            "D": "STIF:Line::C01728:",
            "E": "STIF:Line::C01729:",
        },
        "transilien": {
            "H": "STIF:Line::C01737:",
            "J": "STIF:Line::C01739:",
            "K": "STIF:Line::C01738:",
            "L": "STIF:Line::C01740:",
            "N": "STIF:Line::C01736:",
            "P": "STIF:Line::C01730:",
            "R": "STIF:Line::C01731:",
            "U": "STIF:Line::C01741:",
            "V": "STIF:Line::C02711:",
        },
        "tram": {
            "T1": "STIF:Line::C01389:",
            "T2": "STIF:Line::C01390:",
            "T3a": "STIF:Line::C01391:",
            "T3b": "STIF:Line::C01679:",
            "T4": "STIF:Line::C01843:",
            "T5": "STIF:Line::C01684:",
            "T6": "STIF:Line::C01794:",
            "T7": "STIF:Line::C01774:",
            "T8": "STIF:Line::C01795:",
            "T9": "STIF:Line::C02317:",
            "T10": "STIF:Line::C02528:",
            "T11": "STIF:Line::C01999:",
            "T12": "STIF:Line::C02529:",
            "T13": "STIF:Line::C02344:",
            "T14": "STIF:Line::C02732:",
        },
        "metro": {
            "1": "STIF:Line::C01371:",
            "2": "STIF:Line::C01372:",
            "3": "STIF:Line::C01373:",
            "3bis": "STIF:Line::C01386:",
            "4": "STIF:Line::C01374:",
            "5": "STIF:Line::C01375:",
            "6": "STIF:Line::C01376:",
            "7": "STIF:Line::C01377:",
            "7bis": "STIF:Line::C01387:",
            "8": "STIF:Line::C01378:",
            "9": "STIF:Line::C01379:",
            "10": "STIF:Line::C01380:",
            "11": "STIF:Line::C01381:",
            "12": "STIF:Line::C01382:",
            "13": "STIF:Line::C01383:",
            "14": "STIF:Line::C01384:",
        },
    }

    _line_number: dict[str, str] = {
        line: ref for lines in _lines_by_mode.values() for line, ref in lines.items()
    }

    _line_mode: dict[str, str] = {
        line: mode for mode, lines in _lines_by_mode.items() for line in lines
    }

    _line_reference: dict[str, str] = {v: k for k, v in _line_number.items()}

    @property
    def prim_api_key(self) -> str:
        value = os.getenv("PRIM_API_KEY")

        if not value:
            raise ValueError("PRIM_API_KEY is not set")

        return value

    @property
    def database_url(self) -> str:
        password = os.getenv("POSTGRES_PASSWORD")

        if not password:
            raise ValueError("POSTGRES_PASSWORD is not set")

        if not password.isascii() or not password.isalnum():
            raise ValueError("POSTGRES_PASSWORD must contain only letters and digits")

        user = os.getenv("POSTGRES_USER", "commutewatch")
        host = os.getenv("POSTGRES_HOST", "localhost")
        port = os.getenv("POSTGRES_PORT", "5432")
        db = os.getenv("POSTGRES_DB", "commutewatch")

        return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{db}"

    def _get_version(self):
        return self._app_version

    def _get_name(self):
        return self._app_name

    def get_information(self):
        return {
            "name": self._get_name(),
            "version": self._get_version(),
        }

    def get_line_reference(self, line_number: str) -> str:
        return self._line_number[line_number]

    def has_line(self, line_number: str) -> bool:
        return line_number in self._line_number

    def get_line(self, line_number: str) -> dict[str, str]:
        """Public description of a line. Raises KeyError for an unknown line."""
        return {
            "id": line_number,
            "mode": self._line_mode[line_number],
            "reference": self._line_number[line_number],
        }

    def get_lines(self) -> list[dict[str, str]]:
        return [self.get_line(line) for line in self._line_number]
