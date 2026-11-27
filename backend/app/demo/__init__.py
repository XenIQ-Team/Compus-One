"""Isolated university demo dataset and idempotent seeder package."""

from app.demo.seeder import reset_demo_environment, seed_demo_environment

__all__ = ["reset_demo_environment", "seed_demo_environment"]
