import json

from conftest import CANARIES
from farhang.ingest import prepare
from farhang.privacy import mask


def test_AT_02_6_vault_excluded_from_serialisation():
    result = mask(prepare(CANARIES[1]))
    for rendered in (repr(result), str(result), str(result.model_dump()),
                     json.dumps(result.model_dump()), result.model_dump_json()):
        assert CANARIES[1] not in rendered
    assert result.vault["<PHONE_1>"] == CANARIES[1]
