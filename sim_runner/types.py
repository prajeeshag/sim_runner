from typing import Union
from typing_extensions import TypeAliasType


class JobRunnerError(Exception):
    pass


JSON = TypeAliasType(
    "JSON",
    Union[
        str,
        int,
        float,
        bool,
        None,
        dict[str, "JSON"],  # type: ignore[valid-type]
        list["JSON"],  # type: ignore[valid-type]
    ],
)

JSONDict = dict[str, JSON]
