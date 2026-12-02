resource "render_postgres" "pizzawsb_db" {
  name          = "${var.project_prefix}-postgres"
  plan          = var.db_plan
  region        = var.region
  version       = var.postgres_version
  database_name = "pizzawsb"
  database_user = "pizzawsb_user"
}

resource "render_web_service" "pizzawsb_web" {
  name              = "${var.project_prefix}-web"
  plan              = var.web_plan
  region            = var.region
  health_check_path = "/healthz"

  runtime_source = {
    image = {
      image_url = var.ghcr_image_url
      tag       = var.ghcr_image_tag
    }
  }

  env_vars = {
    PORT = {
      value = "8000"
    }
    DATABASE_URL = {
      value = render_postgres.pizzawsb_db.connection_info.internal_connection_string
    }
    APP_VERSION = {
      value = var.app_version
    }
    BANNER_MESSAGE = {
      value = var.banner_message
    }
  }
}
