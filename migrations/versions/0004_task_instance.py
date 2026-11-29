"""Move provisional tasks into task_instance."""
from datetime import date, datetime, timezone
from uuid import uuid4
from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('task_instance',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('tenant_id', sa.String(80), nullable=False),
        sa.Column('case_id', sa.String(36), sa.ForeignKey('onboarding_case.id'), nullable=False),
        sa.Column('template_id', sa.String(80), nullable=False),
        sa.Column('policy_version', sa.String(80), nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('due_on', sa.Date(), nullable=True),
        sa.Column('completed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('review_reason', sa.String(40), nullable=True),
        sa.Column('hold_from_status', sa.String(20), nullable=True),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint('case_id', 'template_id', 'policy_version'))
    with op.batch_alter_table('audit_record') as batch:
        for name, length in [('from_status',20),('to_status',20),('policy_version',80),('target_type',40),('target_id',36)]:
            batch.add_column(sa.Column(name, sa.String(length), nullable=True))
    bind = op.get_bind()
    cases = sa.table('onboarding_case', sa.column('id', sa.String), sa.column('tenant_id', sa.String), sa.column('tasks', sa.JSON))
    tasks = sa.table('task_instance', *[sa.column(n, t) for n,t in [('id',sa.String),('tenant_id',sa.String),('case_id',sa.String),('template_id',sa.String),('policy_version',sa.String),('status',sa.String),('due_on',sa.Date),('updated_at',sa.DateTime(timezone=True))]])
    for case in bind.execute(sa.select(cases)).mappings():
        for item in case['tasks']:
            bind.execute(tasks.insert().values(id=str(uuid4()), tenant_id=case['tenant_id'], case_id=case['id'], template_id=item['id'], policy_version='g1-provisional', status=item['status'], due_on=date.fromisoformat(item['due_on']) if item['due_on'] else None, updated_at=datetime.now(timezone.utc)))
    with op.batch_alter_table('onboarding_case') as batch:
        batch.drop_column('tasks')


def downgrade():
    with op.batch_alter_table('onboarding_case') as batch:
        batch.add_column(sa.Column('tasks', sa.JSON(), nullable=True))
    bind = op.get_bind()
    cases = sa.table('onboarding_case', sa.column('id',sa.String), sa.column('tasks',sa.JSON))
    tasks = sa.table('task_instance', sa.column('case_id',sa.String), sa.column('template_id',sa.String), sa.column('status',sa.String), sa.column('due_on',sa.Date))
    for case_id in bind.execute(sa.select(cases.c.id)).scalars().all():
        items = bind.execute(sa.select(tasks).where(tasks.c.case_id == case_id).order_by(tasks.c.template_id)).mappings()
        value = [{'id': x['template_id'], 'status': x['status'], 'due_on': x['due_on'].isoformat() if x['due_on'] else None} for x in items]
        bind.execute(cases.update().where(cases.c.id == case_id).values(tasks=value))
    with op.batch_alter_table('onboarding_case') as batch:
        batch.alter_column('tasks', existing_type=sa.JSON(), nullable=False)
    op.drop_table('task_instance')
    with op.batch_alter_table('audit_record') as batch:
        for name in ('target_id','target_type','policy_version','to_status','from_status'):
            batch.drop_column(name)
