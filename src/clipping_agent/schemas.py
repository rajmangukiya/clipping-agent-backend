from pydantic import BaseModel, ConfigDict


class AppModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        # build model from object's attribi=utes too, not just from dict
        from_attributes=True,
    )