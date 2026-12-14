terraform { required_providers { google = { source = "hashicorp/google" version = "~> 6.0" } } }
variable "project_id" { type = string }
variable "region" { type = string default = "asia-south1" }
provider "google" { project = var.project_id region = var.region }

resource "google_bigquery_dataset" "offline" {
  dataset_id = "nbo_7eleven_mvp"
  location   = var.region
  delete_contents_on_destroy = true
}

resource "google_storage_bucket" "artifacts" {
  name                        = "${var.project_id}-nbo-7eleven-mvp-${var.region}"
  location                    = var.region
  uniform_bucket_level_access = true
  force_destroy               = true
}

resource "google_artifact_registry_repository" "repo" {
  location      = var.region
  repository_id = "nbo-repo"
  format        = "DOCKER"
}

resource "google_bigtable_instance" "online" {
  name                = "nbo-7eleven-mvp"
  display_name        = "NBO 7-Eleven MVP"
  deletion_protection = false
  cluster {
    cluster_id   = "nbo-7eleven-c1"
    zone         = "${var.region}-a"
    num_nodes    = 1
    storage_type = "SSD"
  }
}

resource "google_bigtable_table" "customer" {
  name          = "customer-features"
  instance_name = google_bigtable_instance.online.name
  column_family { family = "profile" }
  column_family { family = "affinity" }
  column_family { family = "meta" }
}

resource "google_bigtable_table" "session" {
  name          = "session-features"
  instance_name = google_bigtable_instance.online.name
  column_family { family = "ctx" }
  column_family { family = "basket" }
  column_family { family = "intent" }
  column_family { family = "meta" }
}

resource "google_bigtable_table" "recommendations" {
  name          = "recommendations"
  instance_name = google_bigtable_instance.online.name
  column_family { family = "recommendation" }
  column_family { family = "meta" }
}

resource "google_pubsub_topic" "events" { name = "nbo-7eleven-events" }
resource "google_pubsub_topic" "events_dlq" { name = "nbo-7eleven-events-dlq" }
