variable "render_api_key" {
  description = "Render API key used to authenticate Terraform with the Render API."
  type        = string
  sensitive   = true
}

variable "render_owner_id" {
  description = "Render Owner ID (usr-... or tea-...) under which resources are provisioned."
  type        = string
  sensitive   = true
}

variable "project_prefix" {
  description = "Prefix applied to Render resource names for uniqueness."
  type        = string
  default     = "pizzawsb"
}

variable "region" {
  description = "Render deployment region (e.g. frankfurt, oregon, ohio, singapore)."
  type        = string
  default     = "frankfurt"
}

variable "db_plan" {
  description = "Render PostgreSQL plan (e.g. free, basic_256mb, basic_1gb)."
  type        = string
  default     = "free"
}

variable "web_plan" {
  description = "Render Web Service plan (e.g. free, starter, standard)."
  type        = string
  default     = "free"
}

variable "postgres_version" {
  description = "PostgreSQL major version."
  type        = string
  default     = "16"
}

variable "ghcr_image_url" {
  description = "Full GHCR image URL without tag (e.g. ghcr.io/<github-user>/pizzawsb)."
  type        = string
}

variable "ghcr_image_tag" {
  description = "Container image tag to deploy from GHCR."
  type        = string
  default     = "latest"
}

variable "app_version" {
  description = "Application version banner exposed as APP_VERSION (useful for in-place update demonstration)."
  type        = string
  default     = "1.0.0"
}

variable "banner_message" {
  description = "Banner text displayed on the PizzaWSB home page (useful for in-place update demonstration)."
  type        = string
  default     = "PizzaWSB provisioned with Terraform on Render!"
}
