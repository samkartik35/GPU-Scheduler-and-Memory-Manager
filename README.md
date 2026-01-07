# GPU Scheduler for Machine Learning Workloads

## Project Overview
This project implements a custom **GPU Scheduler and Memory Manager** designed to optimize the execution of mixed Machine Learning workloads (Training and Inference) on limited hardware resources.

The system prioritizes **Inference Latency** (QoS) while maximizing **Training Throughput** by dynamically suspending and resuming low-priority training jobs based on real-time GPU memory pressure.

## Architecture

The system is built in four phases, evolving from basic scripts to a fully monitored, agentic system.

```mermaid
graph TD
    subgraph Phase 2: Scheduling
        Q[Job Queue] --> S[Scheduler]
        S -->|Launch| Worker[Worker Process]
        S -->|Monitor| GPU[GPU Stats]
    end
    
    subgraph Phase 3: Memory Management
        MM[Memory Manager] -->|Poll (1s)| GPU
        MM -->|Suspend/Resume| Worker
        Worker -->|Logs| Logs[(JSONL Logs)]
    end
    
    subgraph Phase 4: Visualization
        Server[Python HTTP Server] -->|Read| Logs
        Server -->|Serve| Dash[Web Dashboard]
        User -->|View| Dash
    end
```

## Key Components

### 1. Scheduler (`phase2/sched`)
- Manages a job queue defined in JSON.
- Handles admission control based on VRAM requirements.
- Guarantees Quality of Service (QoS) for Inference jobs by blocking Training jobs if interference is detected.

### 2. Memory Manager (`phase3/mem_manager.py`)
- **Active Monitoring**: Polls GPU memory usage every 1.0s.
- **Dynamic Policy**:
    - **GREEN state (<75%)**: All systems go.
    - **YELLOW state (75-88%)**: Warning zone.
    - **RED state (>88%)**: **Suspend** training jobs immediately to protect Inference streams.
    - **Recovery**: Resume training only when memory drops consistently below hysteresis threshold.

### 3. Real-Time Dashboard (`phase4`)
- **Backend**: Lightweight Python `http.server` serving raw log data.
- **Frontend**: Modern HTML5/Chart.js interface.
- **Metrics**:
    - Live GPU Memory Usage vs Thresholds.
    - Inference Latency (P50/P99).
    - System Health Status (Green/Yellow/Red).

## Usage Guide

### Prerequisites
- Python 3.8+
- Operating System: Windows (Project uses `psutil` and Windows process management)
- Libraries: `torch`, `psutil` (install via `pip install -r requirements.txt`)

### Running the Full System (Demo)

We have provided a unified runner that launches the entire stack (Scheduler, Memory Manager, and Dashboard) in an infinite loop for demonstration purposes.

1. **Start the Workload**:
   ```powershell
   python -m phase4.demo_forever
   ```
   *This will run indefinitely. Press Ctrl+C to stop.*

2. **Open the Dashboard**:
   ```powershell
   python -m phase4.run_dashboard
   ```
   *This will open `http://localhost:8080` in your web browser.*

## Directory Structure

| Directory | Description |
|-----------|-------------|
| `benchmarks/` | Workload scripts (`infer_stream.py`, `train_heavy.py`). |
| `phase2/` | **Scheduler**: Core logic for queuing and launching jobs. |
| `phase3/` | **Memory Manager**: `mem_manager.py` protection daemon. |
| `phase4/` | **Dashboard**: Visualization tools and demo runners. |
| `tools/` | Utility scripts for plotting and analysis. |

## Results
- **Latency Protection**: Inference P99 latency remains stable even under heavy training load due to aggressive suspension policies.
- **Utilization**: GPU memory is utilized up to the safety limit (RED threshold) without preventing high-priority tasks.
