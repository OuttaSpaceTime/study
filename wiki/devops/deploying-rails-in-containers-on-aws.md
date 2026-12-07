---
title: Deploying Rails in Containers on AWS
aliases:
- dockerized rails deployment
- rails on ecs
- container deployment
- docker deployment
- rolling deploy migrations
tags:
- devops
- docker
- containers
- deployment
- rails
- aws
created: 2026-12-07
updated: 2026-12-07
source_skill: study-walkthrough
flashcard_ids:
- cmxbxin7j0000481a4i2a9v3k
- cmxbxiqs30001481am3bewqoz
- cmxbxivbm0002481aly0es7z3
- cmxbxiyzb0003481a7ozkp493
- cmxbxj3ej0004481aw2p6fzg7
- cmxbxj8230005481av5bzuhz4
- cmxbxjc4u0006481a15gth8z7
- cmxbxjjkx0007481aqdw4s9l3
- cmxbxjoc30008481ahs95nxfn
- cmxbxjrlq0009481aptmabvw0
- cmxbxjv77000a481aal2f7pt4
- cmxbxjyzy000b481ay3776p9g
- cmxbxk2kf000c481akmzzhus4
explorables:
- https://claude.ai/artifact/XCHe25yPGuUY1frU77WqVp
---

# Deploying Rails in Containers on AWS

## TL;DR

The image is the release. CI builds it once and pushes it to a registry, and every environment runs that same image. Because the image is shared, config such as database addresses and secrets comes in as environment variables when the container starts, never baked in. Because a container's disk is thrown away on every deploy, state lives outside it, in object storage and a managed database. And because a rolling deploy starts the new version before it stops the old one, both versions serve traffic for a while, so every migration has to work with both.

## What a Container Is

A container is an ordinary process on the host, fenced in by the host's kernel. It is not a small virtual machine.

- **Kernel**: the core of the operating system and the only program with full control of the hardware. Other programs ask it for anything real (read a file, open a socket, start a process) through system calls. There is one kernel per running machine.
- **Userland**: everything above the kernel, i.e. the shell, libraries, Ruby, your app. A Debian image is Debian's userland and nothing else.
- **Shared kernel**: every container on a host uses the host's kernel. A container built from Debian on an Amazon Linux host prints the Amazon Linux kernel for `uname -r`.
- **Namespaces**: the kernel gives each container its own view of processes, network interfaces, mount points and host name. A process in one container cannot see the processes of another.
- **cgroups**: the kernel caps how much CPU and memory a container may use.

A **virtual machine** is different. A hypervisor emulates hardware, and each VM boots its own kernel on it. That costs more memory and seconds of boot time, and buys stronger isolation. An EC2 instance is itself a VM, so containers on EC2 run inside one.

## Image vs Container

An **image** is a read-only template made of stacked layers. A **container** is one running instance of it, with a thin writable layer of its own on top.

Three containers from one image share the read-only layers. A file one of them writes lands in its own writable layer, so the other two never see it. That layer dies with the container, and a deploy replaces containers. Anything written to local disk (uploads, generated files, `log/production.log`) is gone after the next deploy.

## Why Deploy with Containers

The image carries the Ruby version, system libraries and gems, so every machine runs the same userland. "Works on my machine but the server lacks libvips" stops happening.

The tested artifact is also the shipped artifact. Staging and production run one image byte for byte, and only the injected config differs. Rollback follows from the same idea. The previous image is still in the registry, so rolling back means running it again.

One image also covers every role. The web server, the job worker and one-off tasks such as a console or a migration all run from it with a different command.

## The Build Cache

Each Dockerfile instruction produces a layer. Docker reuses a stored layer when the instruction text and the files it copies are unchanged, and when every layer before it was reused too. Once one layer rebuilds, all later layers rebuild.

```dockerfile
COPY Gemfile Gemfile.lock ./
RUN bundle install
COPY . .
```

A controller edit changes only the input of `COPY . .`, so `bundle install` stays cached. A new gem changes `Gemfile.lock`, the first `COPY` misses the cache, and `bundle install` reruns. Docker knows nothing about Ruby here. It only compares the files each `COPY` brings in.

**The cache lives on the machine that built it.** Your laptop has yesterday's layers. A fresh CI runner has none, so it reinstalls every gem regardless of layer order. Importing a cache fixes that (`docker buildx build --cache-from ...`, for example from the registry).

## The Rails Dockerfile

`rails new` generates a production Dockerfile. It says it is "designed for production, not development".

- **Three stages.** `base` holds the slim Ruby image and runtime packages. `build` adds compilers, runs `bundle install` and precompiles bootsnap and assets. The final stage starts from `base` again and copies only the gems and the app from `build`, so compilers never reach the shipped image.
- **No secret in the image.** Assets compile with `SECRET_KEY_BASE_DUMMY=1`, so the build needs no `RAILS_MASTER_KEY`. The key is passed at run time (`docker run -e RAILS_MASTER_KEY=...`).
- **Non-root user.** The app runs as uid 1000.
- **Entrypoint.** `bin/docker-entrypoint` runs `./bin/rails db:prepare` only when the command is the Rails server, then `exec`s the command. `db:prepare` creates the database if it is missing and otherwise runs pending migrations. A worker or console from the same image does not migrate.
- **Port.** With Thruster (the Rails 8 default) the container listens on 80. With `--skip-thruster` it listens on 3000.
- **`exec` matters.** It makes the server PID 1, so it receives SIGTERM directly when the platform stops the container.

## Config and State

- **Inject config at start.** `DATABASE_URL`, `RAILS_MASTER_KEY` and API keys arrive as environment variables. An image built with the staging database address would write production orders into the staging database, and fixing it would need a rebuild, which means shipping an image nobody tested.
- **Secrets are read once.** ECS injects secrets from Secrets Manager or SSM Parameter Store when the container starts. A rotated secret reaches the app only through new tasks, e.g. a forced new deployment.
- **Files to object storage.** Active Storage writes to S3, not to the container's disk.
- **Data in a managed database.** Postgres runs on RDS, outside the deploy cycle.
- **Logs to STDOUT.** The platform collects them (on ECS, the `awslogs` driver to CloudWatch).

## Running on ECS

ECS (Elastic Container Service) decides where containers run, restarts them when they crash, registers them with the load balancer and swaps in new versions.

- **ECR**: the registry. CI pushes the image here.
- **Task definition**: the versioned recipe, i.e. the image, CPU and memory, environment, secrets and health check. Roughly one service entry of a compose file.
- **Task**: one running copy of a task definition.
- **Service**: keeps the desired number of tasks running, replaces crashed ones, registers them in the load balancer's target group and rolls out new task definitions.
- **Fargate**: runs tasks without servers you manage. Each task gets its own network interface (`awsvpc` mode).
- **Execution role**: used by the platform to pull the image, write logs and fetch secrets. The app cannot use it.
- **Task role**: what the app's own AWS calls use, e.g. S3 for Active Storage.

ECS resolves the image tag to a digest when a deployment starts, so every task of that deployment runs the identical image. Re-pushing a tag does nothing until you force a new deployment.

## Rolling Deploys

A rolling deploy is bounded by two numbers on the service:

| Setting | Default | Meaning |
| --- | --- | --- |
| `minimumHealthyPercent` | 100 | Never fewer healthy tasks than desired |
| `maximumPercent` | 200 | Up to twice the desired count may run |

With 2 desired tasks, ECS starts 2 v2 tasks next to the 2 v1 tasks. Once v2 is healthy, the load balancer sends requests to all four, round robin. Then v1 drains and stops.

**Why v2 starts first.** Stopping v1 first would leave nothing to answer requests while v2 boots and passes its checks. Users would get 502 or 503 errors from the load balancer. The overlap is the price of having no gap.

- **Healthy means the health check passes.** The ALB defaults are path `/`, every 30 s, 5 passes to join and 2 failures to leave. With those defaults a new task waits about 2.5 minutes before it gets traffic. Point the check at `/up`.
- **`/up` proves boot only.** It returns 200 once the app has booted. It does not check the database, which keeps one failing dependency from restarting every task.
- **Grace period.** `healthCheckGracePeriodSeconds` defaults to 0. A slow-booting app can be killed before it ever passes.
- **Draining.** A stopping task is deregistered first and receives no new requests. The target group waits up to its deregistration delay (default 300 s) for in-flight requests. Then ECS sends SIGTERM, and SIGKILL after `stopTimeout` (default 30 s, max 120 s on Fargate).
- **Circuit breaker.** Opt-in (`enable=true, rollback=true`). After repeated failed tasks (at least 3) it rolls back to the last completed deployment. Without it, a broken release is relaunched over and over.
- **Self-healing.** If one of 2 tasks crashes, the service starts a replacement to get back to the desired count.

## Migrations in a Rolling Deploy

The generated entrypoint runs `db:prepare` when the first v2 task boots. From then on v1 tasks keep serving against the migrated schema. **Every migration must work with the code version before it.**

A plain rename breaks that. v2's migration renames `name` to `full_name`, and v1, still serving, queries a column that no longer exists. v2's code is correct, and requests still fail.

The safe way is expand, then contract, over several deploys. The example below splits `users.name` into `first_name` and `last_name`.

| Deploy | Step | Why it is safe |
| --- | --- | --- |
| 1 | Add the new columns. Write both old and new, still read `name`. | Old and new code each find the column they use. |
| 2 | Backfill the new columns for existing rows. | It runs only once no task writes `name` alone. Run it earlier and a v1 request after the backfill leaves an empty `first_name` that nothing fixes. |
| 3 | Read the new columns, still write both. | Rows are complete. Writing both keeps deploy-1 tasks, which still read `name`, correct during this rollout. |
| 4 | Stop using `name`. | No running version reads it any more. |
| 5 | Drop `name`. | During deploy 4's rollout the previous version still used it, so the drop waits one more deploy. |

Each step only needs the version before it to keep working, so the order follows from asking what the still-running old version does.

## Tradeoffs & Gotchas

Practitioner opinion, not ground truth.

- **Migrate in a one-off task, not on boot** (consensus). Run `db:migrate` as a standalone ECS task in the pipeline before updating the service, instead of the entrypoint's `db:prepare`. The Rails default migrates on boot, which works with one task but means every web task tries at start.
- **Concurrent migrations** (contested). Some write that parallel boots corrupt the database. Rails takes an advisory lock and raises `ActiveRecord::ConcurrentMigrationError` for the losers. Rescuing and ignoring that error can hide a real failure in the task holding the lock (single voice).
- **Fargate vs Kamal on a VPS** (consensus on the shape, figures vary). Fargate costs architectural complexity (VPC, ALB, IAM roles, task definitions, infrastructure as code) and around 40 to 55 USD a month for a small always-on app with an ALB. Kamal on one VPS is cheaper and simpler, and is a single point of failure.
- **Right-size task definitions** (single voice). Over-provisioned CPU and memory erase the savings.

> [Note] App Runner is closed to new customers. AWS points to ECS Express Mode, which provisions a Fargate service, ALB, auto scaling and networking from one image and two IAM roles.

## Related Concepts

- [[networking/dns]]: the same overlap rule in an IP move. Keep the old address serving until every cached answer has expired.
- [[rails/postgres/foreign-keys]]: schema changes through migrations, which a rolling deploy has to keep compatible with the previous release.
- [[rails/postgres/database-transactions]]: the transactions a backfill's updates run in.

## References

- [Rails Dockerfile template](https://raw.githubusercontent.com/rails/rails/main/railties/lib/rails/generators/rails/app/templates/Dockerfile.tt): stages, `SECRET_KEY_BASE_DUMMY`, non-root user, ports. The entrypoint is `docker-entrypoint.tt` in the same folder.
- [ECS rolling update deployments](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/deployment-type-ecs.html): min and max percent, digest pinning. Defaults in [service definition parameters](https://docs.aws.amazon.com/AmazonECS/latest/developerguide/service_definition_parameters.html).
- [ALB target group health checks](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/target-group-health-checks.html): check defaults and fail-open behaviour.
- [Kamal deploy](https://kamal-deploy.org/docs/commands/deploy/): the VPS alternative, switching traffic once `/up` returns 200.

**Practitioner / opinion:**

- [Transitioning a monolithic Rails app to Docker and ECS Fargate](https://upgraderuby.pages.dev/articles/transitioning-a-monolithic-rails-app-to-docker-and-aws-ecs-fargate): one-off migration tasks, logs, workers, cost of complexity.
- [Kamal on Linode vs ECS Fargate](https://discoposse.com/2026/04/06/kamal-on-akamai-linode-vs-aws-ecs-fargate-for-sporadic-ruby-on-rails-apps/): cost and operations comparison.
