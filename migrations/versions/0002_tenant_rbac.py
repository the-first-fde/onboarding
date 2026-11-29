"""Add tenant ownership and case assignments."""
from alembic import op
import sqlalchemy as sa

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None

def upgrade():
    for table in ('handoff_event', 'onboarding_case', 'outbox', 'audit_record'):
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column('tenant_id', sa.String(80), nullable=True))
        op.execute(sa.text(f"UPDATE {table} SET tenant_id = 'tenant-demo'"))
        with op.batch_alter_table(table) as batch:
            batch.alter_column('tenant_id', nullable=False)
    with op.batch_alter_table('audit_record') as batch:
        batch.add_column(sa.Column('actor_role', sa.String(20), nullable=True))
    op.execute(sa.text("UPDATE audit_record SET actor_role = 'HR'"))
    with op.batch_alter_table('audit_record') as batch:
        batch.alter_column('actor_role', nullable=False)
    op.create_table('case_access', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('case_id', sa.String(36), sa.ForeignKey('onboarding_case.id'), nullable=False),
        sa.Column('subject_id', sa.String(80), nullable=False), sa.Column('role', sa.String(20), nullable=False),
        sa.UniqueConstraint('case_id', 'subject_id', 'role'))

def downgrade():
    op.drop_table('case_access')
    with op.batch_alter_table('audit_record') as batch:
        batch.drop_column('actor_role')
    for table in ('audit_record', 'outbox', 'onboarding_case', 'handoff_event'):
        with op.batch_alter_table(table) as batch:
            batch.drop_column('tenant_id')
