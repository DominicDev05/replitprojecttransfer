"""Add TP system columns to MonitoringSession and ExitChartPatterns

Revision ID: ec2a199b8b9b
Revises: 4beacc80de34
Create Date: 2025-11-24 14:30:00.000000

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'ec2a199b8b9b'
down_revision = '4beacc80de34'
branch_labels = None
depends_on = None


def upgrade():
    # Add 6 new columns to monitoring_sessions table
    op.add_column('monitoring_sessions', sa.Column('monitoring_started_at', sa.DateTime(), nullable=True))
    op.add_column('monitoring_sessions', sa.Column('monitoring_stopped_at', sa.DateTime(), nullable=True))
    op.add_column('monitoring_sessions', sa.Column('last_check_at', sa.DateTime(), nullable=True))
    op.add_column('monitoring_sessions', sa.Column('tp4_target', sa.Float(), nullable=True))
    op.add_column('monitoring_sessions', sa.Column('highest_roi_seen', sa.Float(), server_default='0.0', nullable=True))
    op.add_column('monitoring_sessions', sa.Column('stop_loss_threshold', sa.Float(), server_default='-50.0', nullable=True))
    
    # Backfill monitoring_started_at from entry_timestamp for existing rows
    op.execute('''
        UPDATE monitoring_sessions 
        SET monitoring_started_at = entry_timestamp 
        WHERE monitoring_started_at IS NULL
    ''')
    
    # Backfill monitoring_stopped_at from stopped_at for existing rows
    op.execute('''
        UPDATE monitoring_sessions 
        SET monitoring_stopped_at = stopped_at 
        WHERE monitoring_stopped_at IS NULL AND stopped_at IS NOT NULL
    ''')
    
    # Backfill last_check_at from last_heartbeat_at for existing rows
    op.execute('''
        UPDATE monitoring_sessions 
        SET last_check_at = last_heartbeat_at 
        WHERE last_check_at IS NULL AND last_heartbeat_at IS NOT NULL
    ''')
    
    # Add 1 new column to exit_chart_patterns table
    op.add_column('exit_chart_patterns', sa.Column('chart_pattern', sa.String(length=100), nullable=True))
    
    # Backfill chart_pattern from candlestick_pattern for existing rows
    op.execute('''
        UPDATE exit_chart_patterns 
        SET chart_pattern = candlestick_pattern 
        WHERE chart_pattern IS NULL AND candlestick_pattern IS NOT NULL
    ''')
    
    # Backfill chart_pattern from chart_formation if still NULL
    op.execute('''
        UPDATE exit_chart_patterns 
        SET chart_pattern = chart_formation 
        WHERE chart_pattern IS NULL AND chart_formation IS NOT NULL
    ''')
    
    # Create indexes for new columns
    op.create_index('idx_monitoring_started', 'monitoring_sessions', ['monitoring_started_at'], unique=False)
    op.create_index('idx_monitoring_stopped', 'monitoring_sessions', ['monitoring_stopped_at'], unique=False)
    op.create_index('idx_last_check', 'monitoring_sessions', ['last_check_at'], unique=False)
    op.create_index('idx_chart_pattern', 'exit_chart_patterns', ['chart_pattern'], unique=False)


def downgrade():
    # Remove indexes
    op.drop_index('idx_chart_pattern', table_name='exit_chart_patterns')
    op.drop_index('idx_last_check', table_name='monitoring_sessions')
    op.drop_index('idx_monitoring_stopped', table_name='monitoring_sessions')
    op.drop_index('idx_monitoring_started', table_name='monitoring_sessions')
    
    # Remove columns from exit_chart_patterns
    op.drop_column('exit_chart_patterns', 'chart_pattern')
    
    # Remove columns from monitoring_sessions
    op.drop_column('monitoring_sessions', 'stop_loss_threshold')
    op.drop_column('monitoring_sessions', 'highest_roi_seen')
    op.drop_column('monitoring_sessions', 'tp4_target')
    op.drop_column('monitoring_sessions', 'last_check_at')
    op.drop_column('monitoring_sessions', 'monitoring_stopped_at')
    op.drop_column('monitoring_sessions', 'monitoring_started_at')
