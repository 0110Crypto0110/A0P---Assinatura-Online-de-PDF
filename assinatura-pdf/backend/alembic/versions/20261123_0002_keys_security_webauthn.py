"""chaves por usuário, atividade de segurança e desafios WebAuthn

Revision ID: 0002
Revises: 0001
"""
from alembic import op
import sqlalchemy as sa

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.add_column("users", sa.Column("private_key_enc", sa.LargeBinary))
    op.add_column("users", sa.Column("certificate_pem", sa.Text))
    op.add_column("users", sa.Column("security_seen_id", sa.BigInteger,
                                     nullable=False, server_default="0"))
    op.create_table(
        "webauthn_challenges",
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("user_id", sa.Uuid),
        sa.Column("purpose", sa.String(16), nullable=False),
        sa.Column("challenge", sa.LargeBinary, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("webauthn_challenges")
    op.drop_column("users", "security_seen_id")
    op.drop_column("users", "certificate_pem")
    op.drop_column("users", "private_key_enc")
