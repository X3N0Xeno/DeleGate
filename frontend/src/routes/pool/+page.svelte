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

<div class="page">
<header class="page-head">
	<div>
		<p class="eyebrow">Unlocked work</p>
		<h1 class="page-title">Task Pool</h1>
		<p class="page-sub">Claim an available task from a project you can access. Tasks shown here are open, unclaimed, and in an unlocked gate.</p>
	</div>
</header>

<section class="pool-toolbar sheet-section">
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
	<div class="rows">
		{#each visibleTasks as task (task.id)}
			<article class="row">
				<div class="row-glyph">
					<span class="stat" data-s={task.status} aria-label={task.status.replace('_', ' ')}></span>
				</div>
				<div class="row-main">
					<button class="row-title" type="button" onclick={() => (selectedTaskId = task.id)}>{task.title}</button>
					<div class="row-meta">
						<span>{projectsState.items.find((project) => project.id === task.project_id)?.name ?? 'Project'}</span>
						<span>{task.gate?.name ?? 'No gate'}</span>
						<span>Start {formatDate(task.start_date)}</span>
						<span>Due {formatDate(task.due_date)}</span>
						{#if task.gate?.target_date}<span>Gate target {formatDate(task.gate.target_date)}</span>{/if}
					</div>
					{#if task.description}<p class="muted task-description">{task.description}</p>{/if}
				</div>
				<div class="row-figs">
					<StatusBadge label={task.priority} tone={task.priority === 'CRIT' || task.priority === 'HIGH' ? 'warn' : 'neutral'} />
					{#if task.is_multiclaimable}<StatusBadge label="Multiclaim" tone="good" />{/if}
					<span>{task.effort_points} effort points</span>
				</div>
				<div class="row-action">
					{#if task.is_blocked}<StatusBadge label="Blocked" tone="danger" />{/if}
					<button class="btn" type="button" disabled={claimBusyId !== null} onclick={() => void claim(task)}>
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
		{#if tasks.length}<button class="btn btn-quiet" type="button" onclick={() => (search = '')}>Clear search</button>{/if}
	</EmptyState>
{/if}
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
	.pool-toolbar,
	.filters {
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

	.task-description {
		max-width: 76ch;
		font-size: var(--fs-sm);
	}

	@media (max-width: 720px) {
		.pool-toolbar {
			align-items: stretch;
			flex-direction: column;
		}

		.filters {
			flex-direction: column;
			align-items: stretch;
		}

	}
</style>
