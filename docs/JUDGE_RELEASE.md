# Run MedEquiFlow from source

Build and run the synthetic decision-support application on your own machine. The source checkout contains both profiles. You need Git, a browser and a Linux-container Docker daemon with BuildKit. You do not need Python, Node, a project account, raw research data, a release archive or an API key. The first build needs network access to the public base images and locked package sources.

| Host | Prerequisite |
| --- | --- |
| macOS | Use an existing compatible Docker Desktop or Linux Docker VM. Apple Silicon targets linux/arm64 and Intel targets linux/amd64. |
| Windows | Use a Linux-container engine, such as Docker Desktop with WSL 2 and virtualization enabled. Run the commands below in PowerShell. |
| Linux | Use Docker Engine with BuildKit and permission to use the daemon. Enable memory and swap accounting. ARM64 and x86-64 select their respective Linux targets. |

Use an existing installation permitted for your use. Allow the Docker VM more than 1 GiB in total to leave capacity for the OS and build. The running application requires one vCPU, 1 GiB and zero additional swap. Port 5178 on IPv4 loopback must be available.

## Build and start

Once the authorized repository is public, use the HTTPS clone URL below. During private preparation, anonymous cloning remains unavailable. For a pinned submission use the published submission revision before building. Run each command as one line from the repository root after cloning.

```text
git clone https://github.com/Asritha7/medequiflow.git
cd medequiflow
docker build -t medequiflow:judge-source .
docker run -d --rm --pull never --name medequiflow-judge -p 127.0.0.1:5178:8000 --read-only --cap-drop ALL --security-opt no-new-privileges --tmpfs /tmp:rw,noexec,nosuid,size=16m --memory 1g --memory-swap 1g --cpus 1 --pids-limit 128 --log-driver local --log-opt max-size=1m --log-opt max-file=3 --stop-timeout 40 medequiflow:judge-source
docker inspect -f '{{.State.Health.Status}}' medequiflow-judge
```

Build for your Docker daemon's native architecture. If a default-platform override is configured, select the intended native target with `docker build --platform linux/arm64 -t medequiflow:judge-source .` or substitute `linux/amd64`. The Dockerfile pins base images and consumes the npm and uv locks. Independent builders may produce different image digests.

Repeat the inspect command until it reports **healthy**. Open [API health](http://127.0.0.1:5178/api/health) and confirm status ok and synthetic true. Open [MedEquiFlow](http://127.0.0.1:5178/). The memory and memory-plus-swap limits are both 1 GiB, leaving zero swap allowance. With cgroup v2, `docker exec medequiflow-judge cat /sys/fs/cgroup/memory.swap.max` should print 0. If Docker warns that swap limits are unsupported, stop and use a daemon with working accounting.

## Trace two decisions

1. **Signature.** In Command Centre select Signature and F03/S01. Open Shortage Radar, then Continuity Planner. Generate the candidate and choose **Check this decision**. The two proposed shipments are 40 and 120 tablets. Required matched replay shows 160 unmet tablets at baseline and zero with the plan. Select **Examine residual risk**, choose **Combined disruption** and **Run simulation**. Compare 230 baseline with 90 candidate unmet tablets. Open Impact & Evidence, select **Full registered suite**, prepare and download the numerical summary and canonical JSON.
2. **Development.** Return to Command Centre, switch profile and select F03/S01. Open Radar and run the forecast. In Planner generate and independently check the new decision. In Laboratory run **Receipt delay**. Open Impact & Evidence, select **Full registered suite**, prepare the numerical summary first, then request canonical JSON. The expected full-JSON response is HTTP 500 with code `output_limit`. Use the retained **Download text** link for the verified 1,453-byte summary. Human review remains simulated. [Detailed walkthrough](DEMO_GUIDE.md)

## Shutdown and recovery

Run `docker stop -t 40 medequiflow-judge`. Docker removes this temporary container. Start again with the same run command. If startup fails, check daemon availability with `docker info`, the port and container name for conflicts, or inspect `docker logs medequiflow-judge` while it exists. A build-time registry error requires access to public registries. For slow startup, wait for health before generating a candidate and run one heavy request at a time.

Exact recovery of the owner-held approved ARM64 manifest uses a separate checksum-verifying launcher. The source-built judge route launches its own image directly. Recorded ARM64 workflows and earlier emulated AMD64 execution do not verify fresh-host installation, native AMD64 or public access. [Deployment evidence](DEPLOYMENT_SPEC.md)

**Verification record.** Both five-screen functional journeys passed on a macOS-hosted ARM64 Docker engine using a clean Git source context and existing build cache. Tests verified the returned decision references, independent checks, disruptions and downloaded evidence. The installed Chrome version differed from the pinned macOS visual baseline, so no new visual comparison is claimed. The judge container stopped cleanly. [Checkpoint record](PROGRESS.md)
