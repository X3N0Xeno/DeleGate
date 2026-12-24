<script lang="ts">
	import { onMount } from 'svelte';
	import { claimTask, getPool } from '#lib/api/tasks';
	import { messageFromError } from '#lib/api/form-errors';
	import type { Task, TaskDetail } from '#lib/api/types';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import TaskDrawer from '#lib/components/TaskDrawer.svelte';
	import { projectsState, refreshWorkspace } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

	let tasks = $state<Task[]>([]);
	let loading = $state(true);
	let error = $state('');
	let selectedProjectId = $state('all');
	let search = $state('');
	let claimBusyId = $state<number | null>(null);
	let claimError = $state('');
	let selectedTaskId = $state<number | null>(null);

	let visibleTasks = $derived(
		tasks.filter((task) => {
			const query = search.trim().toLocaleLowerCase();
			if (!query) return true;
			const projectName = projectsState.items.find((project) => project.id === task.project_id)?.name ?? '';
			return `${task.title} ${task.description} ${task.gate?.name ?? ''} ${projectName}`
				.toLocaleLowerCase()
				.includes(query);
		})
	);

	onMount(async () => {
		if (!projectsState.items.length) {
			await refreshWorkspace().catch((reason: unknown) => {
				notify(messageFromError(reason, 'Project filters could not be loaded.'), 'warning');
			});
		}
		await loadPool();
	});

	async function loadPool(): Promise<void> {
		loading = true;
		error = '';
		try {
			tasks = await getPool(selectedProjectId === 'all' ? undefined : Number(selectedProjectId));
		} catch (reason) {
			error = messageFromError(reason, 'The task pool could not be loaded.');
		} finally {
			loading = false;
		}
	}

	async function changeProject(event: Event): Promise<void> {
		selectedProjectId = (event.currentTarget as HTMLSelectElement).value;
		await loadPool();
	}

	async function claim(task: Task): Promise<void> {
		claimBusyId = task.id;
		claimError = '';
		try {
			await claimTask(task.id);
			tasks = tasks.filter((item) => item.id !== task.id);
			notify(`“${task.title}” claimed.`, 'success');
		} catch (reason) {
			claimError = messageFromError(reason, 'Task could not be claimed.');
			notify(claimError, 'error');
			await loadPool();
		} finally {
			claimBusyId = null;
		}
	}

	async function taskUpdated(_task: TaskDetail): Promise<void> {
		await loadPool();
	}

	async function taskDeleted(_taskId: number): Promise<void> {
		selectedTaskId = null;
		await loadPool();
	}

	function formatDate(value: string | null): string {
		if (!value) return 'Not scheduled';
		return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
			month: 'short',
			day: 'numeric'
		});
	}
</script>

<svelte:head>
	<title>Pool · DeleGate</title>
</svelte:head>

<header class="page-head">
	<div>
		<p class="eyebrow">Unlocked work</p>
		<h1 class="page-title">Task Pool</h1>
		<p class="page-sub">Claim an available task from a project you can access. Tasks shown here are open, unclaimed, and in an unlocked gate.</p>
	</div>
</header>

<section class="pool-toolbar panel">
	<div class="pool-count">
		<strong>{loading ? '…' : tasks.length}</strong>
		<span class="muted">available tasks</span>
	</div>
	<div class="filters">
		<label class="field project-filter">
			<span>Project</span>
			<select class="select" value={selectedProjectId} onchange={changeProject}>
				<option value="all">All accessible projects</option>
				{#each projectsState.items as project (project.id)}
					<option value={String(project.id)}>{project.name}</option>
				{/each}
			</select>
		</label>
		<label class="field search-filter">
			<span>Search</span>
			<input class="input" type="search" bind:value={search} placeholder="Task, project, or gate" />
		</label>
	</div>
</section>

{#if claimError}<ErrorBanner message={claimError} />{/if}
{#if error}
	<ErrorBanner message={error} retry={() => void loadPool()} />
{:else if loading}
	<LoadingSkeleton rows={5} />
{:else if visibleTasks.length}
	<div class="pool-list">
		{#each visibleTasks as task (task.id)}
			<article class="pool-card panel">
				<div class="pool-main">
					<div class="task-badges">
						<StatusBadge label={task.priority} tone={task.priority === 'CRIT' || task.priority === 'HIGH' ? 'warn' : 'neutral'} />
						<StatusBadge label={task.gate?.name ?? 'No gate'} tone="accent" />
						{#if task.is_multiclaimable}<StatusBadge label="Multiclaim" tone="good" />{/if}
					</div>
					<button class="task-title" type="button" onclick={() => (selectedTaskId = task.id)}>
						<h2>{task.title}</h2>
					</button>
					<p class="muted task-description">{task.description || 'No description provided.'}</p>
					<div class="task-metadata">
						<span>{projectsState.items.find((project) => project.id === task.project_id)?.name ?? 'Project'}</span>
						<span>{task.effort_points} effort points</span>
						<span>Start {formatDate(task.start_date)}</span>
						<span>Due {formatDate(task.due_date)}</span>
					</div>
				</div>
				<div class="pool-actions">
					{#if task.gate?.target_date}<span class="hint">Gate target {formatDate(task.gate.target_date)}</span>{/if}
					<button class="button" type="button" disabled={claimBusyId !== null} onclick={() => void claim(task)}>
						{claimBusyId === task.id ? 'Claiming…' : 'Claim'}
					</button>
				</div>
			</article>
		{/each}
	</div>
{:else}
	<EmptyState
		title={tasks.length ? 'No matching tasks' : 'The pool is clear'}
		description={tasks.length ? 'Try another project or search term.' : 'There are no open unclaimed tasks in unlocked gates across these projects.'}
	>
		{#if tasks.length}<button class="button button-quiet" type="button" onclick={() => (search = '')}>Clear search</button>{/if}
	</EmptyState>
{/if}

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
	.pool-toolbar,
	.filters,
	.pool-card,
	.task-badges,
	.task-metadata,
	.pool-actions {
		display: flex;
	}

	.pool-toolbar {
		align-items: end;
		justify-content: space-between;
		gap: 18px;
		margin-bottom: 16px;
	}

	.pool-count {
		display: grid;
		gap: 5px;
		white-space: nowrap;
	}

	.pool-count strong {
		font: 700 var(--fs-2xl) / 1 var(--font-display);
	}

	.filters {
		width: min(100%, 620px);
		align-items: end;
		gap: 12px;
	}

	.project-filter {
		flex: 1.1;
	}

	.search-filter {
		flex: 1;
	}

	.pool-list {
		display: grid;
		gap: 11px;
	}

	.pool-card {
		align-items: center;
		justify-content: space-between;
		gap: 20px;
		padding: calc(var(--row-pad) + 7px) 20px;
		transition: border-color var(--dur-fast);
	}

	.pool-card:hover {
		border-color: color-mix(in srgb, var(--accent) 45%, var(--line));
	}

	.pool-main {
		display: grid;
		min-width: 0;
		gap: 10px;
	}

	.task-badges {
		flex-wrap: wrap;
		gap: 7px;
	}

	.task-title {
		width: fit-content;
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--ink);
		text-align: left;
	}

	.task-title:hover {
		color: var(--accent);
	}

	.task-title h2 {
		font: 700 var(--fs-md) / 1.25 var(--font-display);
	}

	.task-description {
		max-width: 76ch;
		font-size: var(--fs-sm);
	}

	.task-metadata {
		flex-wrap: wrap;
		gap: 7px 16px;
		color: var(--ink-3);
		font: 500 var(--fs-xs) / 1.3 var(--font-mono);
	}

	.pool-actions {
		align-items: end;
		flex-direction: column;
		gap: 10px;
		white-space: nowrap;
	}

	@media (max-width: 720px) {
		.pool-toolbar,
		.pool-card {
			align-items: stretch;
			flex-direction: column;
		}

		.filters {
			flex-direction: column;
			align-items: stretch;
		}

		.pool-actions {
			align-items: center;
			flex-direction: row;
			justify-content: space-between;
		}
	}
</style>
