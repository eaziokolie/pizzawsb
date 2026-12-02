output "postgres_id" {
  description = "Render ID of the provisioned PostgreSQL database."
  value       = render_postgres.pizzawsb_db.id
}

output "postgres_internal_url" {
  description = "Internal PostgreSQL connection string for Render services."
  value       = render_postgres.pizzawsb_db.connection_info.internal_connection_string
  sensitive   = true
}

output "web_service_id" {
  description = "Render ID of the PizzaWSB Web Service."
  value       = render_web_service.pizzawsb_web.id
}

output "web_service_url" {
  description = "Public HTTPS URL of the PizzaWSB Web Service."
  value       = render_web_service.pizzawsb_web.url
}
