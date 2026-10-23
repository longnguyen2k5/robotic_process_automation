export interface FormFieldDefinition {
  name: string;
  label: string;
  type: string; // text, password, number, email, url
  required: boolean;
  placeholder?: string;
}

export interface BlueprintInspectionResponse {
  blueprint_id: string;
  form_fields: FormFieldDefinition[];
}

export interface BlueprintListItem {
  blueprint_id: string;
  path: string;
  description: string;
  inputs?: string[];
}

export interface ValidationResult {
  is_valid: boolean;
  schema_type: string;
  message: string;
  errors: string[];
  warnings: string[];
}

export interface StepSymbolItem {
  step_id: string;
  type: string;
  description: string;
  required_vars: string[];
}

export interface ActionSymbolItem {
  action_id: string;
  description: string;
  inputs: string[];
  outputs: string[];
}

