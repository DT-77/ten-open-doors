# AWS gives every network a default group. Without rules it lets nothing through.
resource "aws_default_security_group" "closed" {
  vpc_id = aws_vpc.main.id
}

# Internet -> load balancer -> servers -> storage and remote login. Nothing else.

resource "aws_security_group" "balancer" {
  name        = "kelip-balancer"
  description = "Load balancer"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "website" {
  security_group_id = aws_security_group.balancer.id
  description       = "Visitors, encrypted"
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_egress_rule" "to_servers" {
  security_group_id            = aws_security_group.balancer.id
  description                  = "To the servers, encrypted"
  referenced_security_group_id = aws_security_group.web.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_security_group" "web" {
  name        = "kelip-web"
  description = "Web servers"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "from_balancer" {
  security_group_id            = aws_security_group.web.id
  description                  = "Only from the load balancer"
  referenced_security_group_id = aws_security_group.balancer.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_vpc_security_group_egress_rule" "to_storage" {
  security_group_id = aws_security_group.web.id
  description       = "Invoices and updates"
  prefix_list_id    = aws_vpc_endpoint.storage.prefix_list_id
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_egress_rule" "to_login" {
  security_group_id            = aws_security_group.web.id
  description                  = "Remote login through AWS"
  referenced_security_group_id = aws_security_group.login.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

resource "aws_security_group" "login" {
  name        = "kelip-login"
  description = "Private road for remote login"
  vpc_id      = aws_vpc.main.id
}

resource "aws_vpc_security_group_ingress_rule" "login_from_servers" {
  security_group_id            = aws_security_group.login.id
  description                  = "Only from the servers"
  referenced_security_group_id = aws_security_group.web.id
  ip_protocol                  = "tcp"
  from_port                    = 443
  to_port                      = 443
}

# These lists are complete. A rule that someone adds by hand shows up in the next plan and is removed.
resource "aws_vpc_security_group_rules_exclusive" "balancer" {
  security_group_id = aws_security_group.balancer.id
  ingress_rule_ids  = [aws_vpc_security_group_ingress_rule.website.id]
  egress_rule_ids   = [aws_vpc_security_group_egress_rule.to_servers.id]
}

resource "aws_vpc_security_group_rules_exclusive" "web" {
  security_group_id = aws_security_group.web.id
  ingress_rule_ids  = [aws_vpc_security_group_ingress_rule.from_balancer.id]
  egress_rule_ids   = [aws_vpc_security_group_egress_rule.to_storage.id, aws_vpc_security_group_egress_rule.to_login.id]
}

resource "aws_vpc_security_group_rules_exclusive" "login" {
  security_group_id = aws_security_group.login.id
  ingress_rule_ids  = [aws_vpc_security_group_ingress_rule.login_from_servers.id]
  egress_rule_ids   = []
}
