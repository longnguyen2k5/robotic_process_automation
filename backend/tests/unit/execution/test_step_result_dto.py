from backend.app.domains.execution.application.dtos.executor_result_dto import (
    ExecutorResultDTO,
)


class TestExecutorResultDTO:
    def test_step_result_dto_success(self):
        dto = ExecutorResultDTO(
            status="SUCCESS",
            duration_ms=150.5,
            extracted_data={"page_title": "Luigi's Pizza Studio"},
        )
        assert dto.status == "SUCCESS"
        assert dto.duration_ms == 150.5
        assert dto.error_code is None
        assert dto.error_message is None
        assert dto.extracted_data == {"page_title": "Luigi's Pizza Studio"}

    def test_step_result_dto_failed(self):
        dto = ExecutorResultDTO(
            status="FAILED",
            duration_ms=5002.0,
            error_code="PW_TIMEOUT",
            error_message="Timeout 5000ms exceeded waiting for element",
        )
        assert dto.status == "FAILED"
        assert dto.duration_ms == 5002.0
        assert dto.error_code == "PW_TIMEOUT"
        assert "Timeout 5000ms exceeded" in dto.error_message
        assert dto.extracted_data is None

    def test_step_result_dto_defaults(self):
        dto = ExecutorResultDTO(
            status="SUCCESS",
        )
        assert dto.duration_ms == 0.0
        assert dto.error_code is None
        assert dto.error_message is None
        assert dto.extracted_data is None
