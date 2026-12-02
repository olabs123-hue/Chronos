variable "aws_region" {
  type    = string
  default = "eu-west-1"
}

variable "name_prefix" {
  type    = string
  default = "chronos-demo"
  validation {
    condition     = can(regex("^[a-z0-9-]{3,22}$", var.name_prefix))
    error_message = "Use 3–22 lowercase letters, digits or hyphens."
  }
}

variable "snapshot_key" {
  type    = string
  default = "fictional/chronos-demo.sqlite3"
}
