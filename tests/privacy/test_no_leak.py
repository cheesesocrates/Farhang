import logging

from conftest import CANARIES


def test_AT_02_5_pipeline_no_leak(pipeline, caplog):
    message = "; ".join(CANARIES)
    with caplog.at_level(logging.DEBUG):
        result = pipeline.understand(message, "xx-mini", explain=True)
    outputs = (result.model_dump_json(), repr(result), caplog.text,
               repr([record.__dict__ for record in caplog.records]))
    for canary in CANARIES:
        for output in outputs:
            assert canary not in output
