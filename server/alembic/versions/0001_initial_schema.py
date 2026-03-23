"""Initial schema

Revision ID: 0001
Revises: 
Create Date: 2024-01-01 00:00:00.000000
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create enum types
    leadstatus_enum = postgresql.ENUM(
        'pending', 'ocr_processing', 'ocr_complete', 'enriching',
        'enrichment_complete', 'approved', 'rejected', 'error',
        name='leadstatus'
    )
    confidence_enum = postgresql.ENUM('high', 'medium', 'low', name='confidence')
    messagedirection_enum = postgresql.ENUM('outbound', 'inbound', name='messagedirection')
    messagestatus_enum = postgresql.ENUM('queued', 'sent', 'delivered', 'failed', 'replied', name='messagestatus')
    messagechannel_enum = postgresql.ENUM('sms', 'email', name='messagechannel')

    leadstatus_enum.create(op.get_bind(), checkfirst=True)
    confidence_enum.create(op.get_bind(), checkfirst=True)
    messagedirection_enum.create(op.get_bind(), checkfirst=True)
    messagestatus_enum.create(op.get_bind(), checkfirst=True)
    messagechannel_enum.create(op.get_bind(), checkfirst=True)

    # users
    op.create_table(
        'users',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column('email', sa.String(255), nullable=False),
        sa.Column('password_hash', sa.String(255), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('role', sa.String(50), nullable=False, server_default='user'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='true'),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_users_email', 'users', ['email'], unique=True)

    # leads (without chosen_candidate_id FK initially)
    op.create_table(
        'leads',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column('created_by', postgresql.UUID(as_uuid=False), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('status', leadstatus_enum, nullable=False, server_default='pending'),
        sa.Column('status_detail', sa.Text(), nullable=True),
        sa.Column('image_url', sa.Text(), nullable=True),
        sa.Column('raw_ocr_text', sa.Text(), nullable=True),
        sa.Column('extracted_json', postgresql.JSONB(), nullable=True),
        sa.Column('edited_json', postgresql.JSONB(), nullable=True),
        sa.Column('chosen_candidate_id', postgresql.UUID(as_uuid=False), nullable=True),
        sa.Column('do_not_contact', sa.Boolean(), nullable=False, server_default='false'),
    )

    # candidate_sites
    op.create_table(
        'candidate_sites',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column('lead_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('leads.id'), nullable=False),
        sa.Column('url', sa.Text(), nullable=False),
        sa.Column('source_type', sa.String(50), nullable=False, server_default='search'),
        sa.Column('score', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('confidence', confidence_enum, nullable=False, server_default='low'),
        sa.Column('evidence_json', postgresql.JSONB(), nullable=True),
        sa.Column('extracted_site_json', postgresql.JSONB(), nullable=True),
        sa.Column('logo_crop_url', sa.Text(), nullable=True),
        sa.Column('candidate_logo_urls', postgresql.JSONB(), nullable=True),
        sa.Column('similarity_score', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )

    # Now add the FK constraint for chosen_candidate_id (use_alter pattern)
    op.create_foreign_key(
        'fk_lead_chosen_candidate',
        'leads',
        'candidate_sites',
        ['chosen_candidate_id'],
        ['id'],
    )

    # messages
    op.create_table(
        'messages',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column('lead_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('leads.id'), nullable=False),
        sa.Column('direction', messagedirection_enum, nullable=False),
        sa.Column('channel', messagechannel_enum, nullable=False),
        sa.Column('to_value', sa.String(255), nullable=False),
        sa.Column('from_value', sa.String(255), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('status', messagestatus_enum, nullable=False, server_default='queued'),
        sa.Column('provider_message_id', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )

    # suppression
    op.create_table(
        'suppression',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column('channel', sa.String(50), nullable=False),
        sa.Column('value', sa.String(255), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )
    op.create_index('ix_suppression_value', 'suppression', ['value'])

    # audit_logs
    op.create_table(
        'audit_logs',
        sa.Column('id', postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('users.id'), nullable=True),
        sa.Column('lead_id', postgresql.UUID(as_uuid=False), sa.ForeignKey('leads.id'), nullable=True),
        sa.Column('action', sa.String(100), nullable=False),
        sa.Column('metadata_json', postgresql.JSONB(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
    )


def downgrade() -> None:
    op.drop_constraint('fk_lead_chosen_candidate', 'leads', type_='foreignkey')
    op.drop_table('audit_logs')
    op.drop_table('suppression')
    op.drop_table('messages')
    op.drop_table('candidate_sites')
    op.drop_table('leads')
    op.drop_table('users')

    for enum_name in ['leadstatus', 'confidence', 'messagedirection', 'messagestatus', 'messagechannel']:
        postgresql.ENUM(name=enum_name).drop(op.get_bind(), checkfirst=True)
