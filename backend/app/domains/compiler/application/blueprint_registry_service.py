from backend.app.domains.compiler.application.dtos.parsed_blueprint import (
    ParsedBlueprintDTO,
)
from backend.app.domains.compiler.infrastructure.gitops_loader import (
    GitOpsLoader,
)


class BlueprintRegistryService:
    def __init__(self, gitops_loader: GitOpsLoader):
        self.gitops_loader = gitops_loader
        # self._parsed_cache: dict[str, ParsedBlueprintDTO] = {}

    def get_parsed_blueprint(self, blueprint_id: str) -> ParsedBlueprintDTO:
        # Tạm thời không sử dụng vì vấn đề phải xử lý invalid cache khá khó.
        # if blueprint_id in self._parsed_cache:
        #     return self._parsed_cache[blueprint_id]

        parsed_blueprint = self.gitops_loader.parse_blueprint(blueprint_id)
        # self._parsed_cache[blueprint_id] = parsed_blueprint
        return parsed_blueprint
