from __future__ import annotations

from fastapi import Request

from app.config import Config
from app.services.ingestion import IngestionService
from app.services.scaling import ScalingService
from app.services.throughput import ThroughputMeter
from app.services.workers import WorkerService


def get_config(request: Request) -> Config:
    return request.app.state.config


def get_ingestion(request: Request) -> IngestionService:
    return request.app.state.ingestion_service


def get_worker_service(request: Request) -> WorkerService:
    return request.app.state.worker_service


def get_scaling_service(request: Request) -> ScalingService:
    return request.app.state.scaling_service


def get_throughput_meter(request: Request) -> ThroughputMeter:
    return request.app.state.throughput_meter


def get_sensors_repo(request: Request):
    return request.app.state.sensors_repo


def get_readings_repo(request: Request):
    return request.app.state.readings_repo
