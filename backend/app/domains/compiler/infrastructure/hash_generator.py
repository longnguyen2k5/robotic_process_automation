# backend/app/domains/compiler/infrastructure/hash_generator.py
import hashlib
import json
from typing import Any

class MerkleHashGenerator:
    """Chịu trách nhiệm băm dữ liệu thành mã SHA-256"""
    
    @staticmethod
    def calculate_sha256(data: str) -> str:
        return hashlib.sha256(data.encode('utf-8')).hexdigest()

    @classmethod
    def get_step_hash(cls, raw_step_dict: dict[str, Any]) -> str:
        step_str = json.dumps(raw_step_dict, sort_keys=True)
        return cls.calculate_sha256(step_str)

    @classmethod
    def get_action_hash(cls, raw_action_dict: dict, step_hashes: list[str]) -> str:
        action_str = json.dumps(raw_action_dict, sort_keys=True)
        combined = action_str + "".join(step_hashes)
        return cls.calculate_sha256(combined)

    @classmethod
    def get_blueprint_hash(cls, raw_blueprint_dict: dict, action_hashes: list[str]) -> str:
        bp_str = json.dumps(raw_blueprint_dict, sort_keys=True)
        combined = bp_str + "".join(action_hashes)
        return cls.calculate_sha256(combined)