JSON = str | int | float | bool | None | dict[str, "JSON"] | list["JSON"]
JSONDict = dict[str, JSON]


class WorkflowError(Exception):
    pass
