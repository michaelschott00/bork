# Private registry for the control service's image. The cluster's machines may
# already pull from it, through the EKS module's default node permissions.
resource "aws_ecr_repository" "control_service" {
  name = "control-service"

  # Lets terraform destroy remove the repository while it still holds images.
  force_delete = true
}

output "control_service_repository" {
  value = aws_ecr_repository.control_service.repository_url
}
