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

<div class="page">
	<header class="page-head">
		<div>
			<h1 class="page-title">Good work, {authState.me?.user.first_name || authState.me?.user.username}.</h1>
			<p class="page-sub">A live view of your Groves, project progress, available work, and the week ahead.</p>
		</div>
		<div class="head-actions">
			<a class="btn btn-ghost" href="/projects?create=grove">New Grove</a>
			{#if canCreateProject}<a class="btn" href="/projects?create=project">New Project</a>{/if}
		</div>
	</header>

	{#if workspaceError}<ErrorBanner message={workspaceError} />{/if}

	<dl class="stats">
		<div class="stat-item"><dt>Accessible Groves</dt><dd>{workspaceLoading ? '…' : projectsState.groves.length}</dd></div>
		<div class="stat-item"><dt>Accessible Projects</dt><dd>{workspaceLoading ? '…' : projectsState.items.length}</dd></div>
		<div class="stat-item"><dt>Open to mine</dt><dd>{poolLoading ? '…' : poolTasks.length}</dd></div>
		<div class="stat-item"><dt>Next seven days</dt><dd>{scheduleLoading ? '…' : previewSchedule.length}</dd></div>
	</dl>

	<section class="split">
		<div class="pane pane-main">
			<div class="pane-head">
				<h2 class="pane-title">Projects</h2>
				<a class="pane-aux" href="/projects">Browse all</a>
			</div>
			{#if workspaceLoading}
				<LoadingSkeleton rows={3} />
			{:else if previewProjects.length}
				<ul class="rows">
					{#each previewProjects as project (project.id)}
						<li class="row">
							<span class="row-glyph"><svg class="ico" aria-hidden="true"><use href="#i-board" /></svg></span>
							<div class="row-main">
								<a class="row-title" href={`/projects/${project.id}`}>{project.name}</a>
								<p class="row-meta">
									{#if project.grove}<span class="gate-pill">{project.grove.name}</span>{/if}
									<span>{project.completed_count} of {project.task_count} tasks complete</span>
									<span>{project.role.replace('_', ' ')}</span>
								</p>
								<ProgressBar value={project.progress_percent} label={`${project.name} progress`} />
							</div>
							<span class="row-figs mono">{project.progress_percent}%</span>
							<div class="row-action"><a class="btn btn-sm btn-ghost" href={`/projects/${project.id}`}>Open</a></div>
						</li>
					{/each}
				</ul>
			{:else}
				<EmptyState title="No accessible projects yet" description="Create a Grove and project to begin organizing work." />
			{/if}
			<section class="section-gap">
				<div class="pane-head">
					<h2 class="pane-title">Groves</h2>
					<span class="pane-aux mono">{projectsState.groves.length}</span>
				</div>
				{#if previewGroves.length}
					<ul class="rows">
						{#each previewGroves as grove (grove.id)}
							<li class="row">
								<span class="row-glyph"><svg class="ico" aria-hidden="true"><use href="#i-gate" /></svg></span>
								<div class="row-main">
									<a class="row-title" href="/projects">{grove.name}</a>
									<p class="row-meta"><span>{grove.role}</span>{#if grove.description}<span>{grove.description}</span>{/if}</p>
								</div>
								<div class="row-action"><StatusBadge label={grove.role} tone={grove.role === 'ADMIN' ? 'accent' : 'neutral'} /></div>
							</li>
						{/each}
					</ul>
				{:else if !workspaceLoading}
					<p class="empty">No accessible Groves yet.</p>
				{/if}
			</section>
		</div>

		<aside class="pane pane-side">
			<div class="pane-head">
				<h2 class="pane-title">Open to mine</h2>
				<a class="pane-aux mono" href="/pool">{poolTasks.length} ready</a>
			</div>
			{#if poolError}
				<ErrorBanner message={poolError} />
			{:else if poolLoading}
				<LoadingSkeleton rows={3} />
			{:else if previewTasks.length}
				<ul class="rows">
					{#each previewTasks as task (task.id)}
						<li class="row">
							<span class="row-glyph"><span class="prio" data-p={task.priority} aria-label={`Priority ${task.priority}`}><i></i><i></i><i></i><i></i></span></span>
							<div class="row-main">
								<button class="row-title" type="button" onclick={() => (selectedTaskId = task.id)}>{task.title}</button>
								<p class="row-meta">
									<span class="gate-pill">{task.gate?.name ?? 'No gate'}</span>
									<span>{projectsState.items.find((project) => project.id === task.project_id)?.name ?? 'Project'}</span>
								</p>
							</div>
							<span class="row-figs mono">{task.effort_points} pts</span>
						</li>
					{/each}
				</ul>
			{:else}
				<EmptyState title="Nothing waiting in the pool" description="There are no unlocked, unclaimed tasks in the projects you can access." />
			{/if}

			<section class="section-gap">
				<div class="pane-head">
					<h2 class="pane-title">Schedule</h2>
					<a class="pane-aux" href="/schedule">Open</a>
				</div>
				{#if scheduleError}
					<ErrorBanner message={scheduleError} />
				{:else if scheduleLoading}
					<LoadingSkeleton rows={3} />
				{:else if previewSchedule.length}
					<ul class="rows">
						{#each previewSchedule as task (task.id)}
							<li class="row">
								<span class="row-glyph"><svg class="ico" aria-hidden="true"><use href="#i-calendar" /></svg></span>
								<div class="row-main">
									<a class="row-title" href="/schedule">{task.title}</a>
									<p class="row-meta">
										<span>{prettyDate(taskDate(task))}</span>
										<span>{projectsState.items.find((project) => project.id === task.project_id)?.name ?? 'Project'}</span>
									</p>
								</div>
								<span class="row-figs mono">{task.effort_points} pts</span>
							</li>
						{/each}
					</ul>
				{:else}
					<EmptyState title="A clear week ahead" description="No tasks have schedule dates in the next seven days." />
				{/if}
			</section>
		</aside>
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
