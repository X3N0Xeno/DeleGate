<script lang="ts">
	import { onMount } from 'svelte';
	import { getPool } from '#lib/api/tasks';
	import { getSchedule } from '#lib/api/schedule';
	import type { ScheduleResponse, Task, TaskDetail } from '#lib/api/types';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import ProgressBar from '#lib/components/ProgressBar.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import TaskDrawer from '#lib/components/TaskDrawer.svelte';
	import { refreshWorkspace, projectsState } from '#lib/stores/projects.svelte';
	import { authState } from '#lib/stores/auth.svelte';
	import { messageFromError } from '#lib/api/form-errors';

	let workspaceLoading = $state(true);
	let workspaceError = $state('');
	let poolLoading = $state(true);
	let poolError = $state('');
	let poolTasks = $state<Task[]>([]);
	let scheduleLoading = $state(true);
	let scheduleError = $state('');
	let schedule = $state<ScheduleResponse | null>(null);
	let selectedTaskId = $state<number | null>(null);

	let canCreateProject = $derived(
		projectsState.groves.length === 0 ||
			projectsState.groves.some((grove) => grove.role === 'ADMIN')
	);
	let previewProjects = $derived(projectsState.items.slice(0, 4));
	let previewGroves = $derived(projectsState.groves.slice(0, 4));
	let previewTasks = $derived(poolTasks.slice(0, 3));
	let previewSchedule = $derived(schedule?.tasks.slice(0, 4) ?? []);

	onMount(async () => {
		const start = new Date();
		const end = new Date(start);
		end.setDate(end.getDate() + 6);

		const workspaceRequest = refreshWorkspace()
			.catch((error: unknown) => {
				workspaceError = messageFromError(error, 'Workspace summaries could not be loaded.');
			})
			.finally(() => {
				workspaceLoading = false;
			});
		const poolRequest = getPool()
			.then((items) => {
				poolTasks = items;
			})
			.catch((error: unknown) => {
				poolError = messageFromError(error, 'The Task Pool preview could not be loaded.');
			})
			.finally(() => {
				poolLoading = false;
			});
		const scheduleRequest = getSchedule({ start: dateKey(start), end: dateKey(end) })
			.then((result) => {
				schedule = result;
			})
			.catch((error: unknown) => {
				scheduleError = messageFromError(error, 'The Schedule preview could not be loaded.');
			})
			.finally(() => {
				scheduleLoading = false;
			});

		await Promise.all([workspaceRequest, poolRequest, scheduleRequest]);
	});

	function dateKey(date: Date): string {
		const year = date.getFullYear();
		const month = String(date.getMonth() + 1).padStart(2, '0');
		const day = String(date.getDate()).padStart(2, '0');
		return `${year}-${month}-${day}`;
	}

	function taskDate(task: Task): string | null {
		const currentSchedule = schedule;
		if (!currentSchedule) return null;
		return [task.start_date, task.due_date, task.target_release_date]
			.filter((value): value is string => value !== null && value >= currentSchedule.start && value <= currentSchedule.end)
			.sort()[0] ?? null;
	}

	function prettyDate(value: string | null): string {
		if (!value) return 'Date not set';
		return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
			month: 'short',
			day: 'numeric'
		});
	}

	async function refreshPoolPreview(): Promise<void> {
		try {
			poolTasks = await getPool();
			poolError = '';
		} catch (error) {
			poolError = messageFromError(error, 'The Task Pool preview could not be loaded.');
		}
	}

	async function taskUpdated(_task: TaskDetail): Promise<void> {
		await refreshPoolPreview();
	}

	async function taskDeleted(_taskId: number): Promise<void> {
		selectedTaskId = null;
		await refreshPoolPreview();
	}
</script>

<svelte:head>
	<title>Dashboard · DeleGate</title>
</svelte:head>

<header class="page-head dashboard-head">
	<div>
		<p class="eyebrow">Workspace overview</p>
		<h1 class="page-title">Good work, {authState.me?.user.first_name || authState.me?.user.username}.</h1>
		<p class="page-sub">A live view of your Groves, project progress, available work, and the week ahead.</p>
	</div>
	<div class="quick-actions">
		<a class="button button-quiet" href="/projects?create=grove">New Grove</a>
		{#if canCreateProject}
			<a class="button" href="/projects?create=project">New Project</a>
		{/if}
	</div>
</header>

{#if workspaceError}
	<ErrorBanner message={workspaceError} />
{/if}

<section class="summary-grid" aria-label="Workspace summaries">
	<article class="panel summary-card grove-summary">
		<div class="summary-heading">
			<div>
				<p class="eyebrow">Accessible Groves</p>
				<h2>{workspaceLoading ? '…' : projectsState.groves.length}</h2>
			</div>
			<span class="summary-mark" aria-hidden="true">G</span>
		</div>
		{#if previewGroves.length}
			<ul class="summary-links">
				{#each previewGroves as grove (grove.id)}
					<li>
						<a href="/projects">{grove.name}</a>
						<StatusBadge label={grove.role} tone={grove.role === 'ADMIN' ? 'accent' : 'neutral'} />
					</li>
				{/each}
			</ul>
		{:else if !workspaceLoading}
			<p class="muted">No accessible Groves yet.</p>
		{/if}
		<a class="summary-footer" href="/projects">Browse workspace directory <span aria-hidden="true">→</span></a>
	</article>

	<article class="panel summary-card project-summary">
		<div class="summary-heading">
			<div>
				<p class="eyebrow">Accessible Projects</p>
				<h2>{workspaceLoading ? '…' : projectsState.items.length}</h2>
			</div>
			<span class="summary-mark" aria-hidden="true">P</span>
		</div>
		{#if previewProjects.length}
			<ul class="project-preview">
				{#each previewProjects as project (project.id)}
					<li>
						<a href={`/projects/${project.id}`}>
							<span>{project.name}</span>
							<strong>{project.progress_percent}%</strong>
						</a>
						<ProgressBar value={project.progress_percent} label={`${project.name} progress`} />
					</li>
				{/each}
			</ul>
		{:else if !workspaceLoading}
			<p class="muted">No accessible Projects yet.</p>
		{/if}
		<a class="summary-footer" href="/projects">Open all Projects <span aria-hidden="true">→</span></a>
	</article>
</section>

<div class="preview-grid">
	<section class="panel preview-panel">
		<header class="preview-head">
			<div>
				<p class="eyebrow">Available now</p>
				<h2>Open Task Pool</h2>
			</div>
			<a class="button button-quiet" href="/pool">Open Pool</a>
		</header>
		{#if poolError}
			<ErrorBanner message={poolError} />
		{:else if poolLoading}
			<LoadingSkeleton rows={3} />
		{:else}
			<div class="pool-count">
				<strong>{poolTasks.length}</strong>
				<span class="muted">unlocked, unclaimed tasks</span>
			</div>
			{#if previewTasks.length}
				<ul class="task-preview">
					{#each previewTasks as task (task.id)}
						<li>
							<button class="task-preview-link" type="button" onclick={() => (selectedTaskId = task.id)}>
								<strong>{task.title}</strong>
								<span class="hint">{task.project_id ? projectsState.items.find((project) => project.id === task.project_id)?.name ?? 'Project' : 'Project'} · {task.gate?.name ?? 'No gate'}</span>
							</button>
							<StatusBadge label={task.priority} tone={task.priority === 'CRIT' || task.priority === 'HIGH' ? 'warn' : 'neutral'} />
						</li>
					{/each}
				</ul>
			{:else}
				<EmptyState title="Nothing waiting in the pool" description="There are no unlocked, unclaimed tasks in the projects you can access." />
			{/if}
		{/if}
	</section>

	<section class="panel preview-panel">
		<header class="preview-head">
			<div>
				<p class="eyebrow">Next seven days</p>
				<h2>Schedule preview</h2>
			</div>
			<a class="button button-quiet" href="/schedule">Open Schedule</a>
		</header>
		{#if scheduleError}
			<ErrorBanner message={scheduleError} />
		{:else if scheduleLoading}
			<LoadingSkeleton rows={3} />
		{:else if previewSchedule.length}
			<ul class="schedule-preview">
				{#each previewSchedule as task (task.id)}
					<li>
						<div class="date-stamp">
							<strong>{prettyDate(taskDate(task))}</strong>
							<span>{task.project_id ? projectsState.items.find((project) => project.id === task.project_id)?.name ?? 'Project' : 'Project'}</span>
						</div>
						<a href="/schedule">{task.title}</a>
					</li>
				{/each}
			</ul>
		{:else}
			<EmptyState title="A clear week ahead" description="No tasks have schedule dates in the next seven days." />
		{/if}
	</section>
</div>

{#if selectedTaskId !== null}
	{#key selectedTaskId}
		<TaskDrawer
			taskId={selectedTaskId}
			onClose={() => (selectedTaskId = null)}
			onUpdated={taskUpdated}
			onDeleted={taskDeleted}
		/>
	{/key}
{/if}

<style>
	.dashboard-head {
		align-items: end;
	}

	.quick-actions {
		display: flex;
		flex-wrap: wrap;
		gap: 9px;
	}

	.summary-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 14px;
	}

	.summary-card,
	.preview-panel {
		display: grid;
		align-content: start;
		gap: 18px;
	}

	.summary-heading,
	.preview-head {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.summary-heading h2 {
		margin-top: 5px;
		font: 700 var(--fs-2xl) / 1 var(--font-display);
		letter-spacing: -0.045em;
	}

	.summary-mark {
		display: grid;
		width: 40px;
		height: 40px;
		place-items: center;
		border: 1px solid var(--line);
		border-radius: 50% 50% 5px 50%;
		color: var(--accent);
		font: 700 var(--fs-md) / 1 var(--font-display);
		transform: rotate(-8deg);
	}

	.summary-links,
	.project-preview,
	.task-preview,
	.schedule-preview {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.summary-links {
		gap: 8px;
	}

	.summary-links li,
	.task-preview li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
	}

	.summary-links a {
		overflow: hidden;
		color: var(--ink);
		font-weight: 600;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.project-preview {
		gap: 13px;
	}

	.project-preview li {
		display: grid;
		gap: 6px;
	}

	.project-preview a {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		color: var(--ink);
		font-size: var(--fs-sm);
	}

	.project-preview strong {
		color: var(--accent);
		font-family: var(--font-mono);
		font-size: var(--fs-xs);
	}

	.summary-footer {
		display: flex;
		justify-content: space-between;
		padding-top: 11px;
		border-top: 1px solid var(--line);
		font-size: var(--fs-sm);
		font-weight: 600;
	}

	.preview-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 14px;
		margin-top: 14px;
	}

	.preview-head h2 {
		margin-top: 5px;
		font: 700 var(--fs-lg) / 1.2 var(--font-display);
	}

	.pool-count {
		display: flex;
		align-items: baseline;
		gap: 9px;
	}

	.pool-count strong {
		font: 700 var(--fs-xl) / 1 var(--font-display);
	}

	.task-preview {
		gap: 12px;
	}

	.task-preview li {
		padding-top: 11px;
		border-top: 1px solid var(--line);
	}

	.task-preview-link {
		display: grid;
		min-width: 0;
		gap: 3px;
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--ink);
		text-align: left;
		cursor: pointer;
	}

	.task-preview-link:hover {
		color: var(--accent);
	}

	.task-preview-link strong {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.task-preview-link .hint {
		overflow: hidden;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.schedule-preview {
		gap: 0;
	}

	.schedule-preview li {
		display: grid;
		grid-template-columns: minmax(90px, 0.6fr) minmax(0, 1fr);
		align-items: center;
		gap: 14px;
		padding: 11px 0;
		border-top: 1px solid var(--line);
	}

	.date-stamp {
		display: grid;
		gap: 3px;
	}

	.date-stamp strong {
		font: 600 var(--fs-xs) / 1.2 var(--font-mono);
	}

	.date-stamp span {
		overflow: hidden;
		color: var(--ink-3);
		font-size: 0.68rem;
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.schedule-preview a {
		color: var(--ink);
		font-size: var(--fs-sm);
		font-weight: 600;
	}

	@media (max-width: 850px) {
		.preview-grid {
			grid-template-columns: 1fr;
		}
	}

	@media (max-width: 650px) {
		.summary-grid {
			grid-template-columns: 1fr;
		}

		.dashboard-head {
			align-items: start;
			flex-direction: column;
		}
	}
</style>
