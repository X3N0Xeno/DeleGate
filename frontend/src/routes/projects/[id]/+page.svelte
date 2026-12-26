<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { getProject, getProjectBoard } from '#lib/api/projects';
	import type { Gate, ProjectSummary, Task } from '#lib/api/types';
	import { setActiveProject } from '#lib/stores/projects.svelte';
	import TaskDrawer from '#lib/components/TaskDrawer.svelte';

	type View = 'gates' | 'board' | 'sprints' | 'roadmap' | 'calendar' | 'list';

	let loading = $state(true);
	let error = $state('');
	let project = $state<ProjectSummary | null>(null);
	let gates = $state<Gate[]>([]);
	let tasks = $state<Task[]>([]);
	let selectedTaskId = $state<number | null>(null);
	let statusFilter = $state('all');
	let gateFilter = $state('all');
	let activeView = $state<View>((page.url.searchParams.get('view') as View) ?? 'gates');

	const views: Array<{ id: View; label: string }> = [
		{ id: 'gates', label: 'Stage-Gates' },
		{ id: 'board', label: 'Kanban Board' },
		{ id: 'sprints', label: 'Backlogs & Sprints' },
		{ id: 'roadmap', label: 'Visual Roadmap' },
		{ id: 'calendar', label: 'Calendar' },
		{ id: 'list', label: 'Spreadsheet List' }
	];

	onMount(async () => {
		const id = Number(page.params.id);
		if (!Number.isSafeInteger(id) || id < 1) {
			error = 'The project ID is invalid.';
			loading = false;
			return;
		}
		try {
			project = await getProject(id);
			setActiveProject(id);
			const board = await getProjectBoard(id);
			gates = board.gates;
			tasks = board.columns.flatMap((column) => column.tasks);
		} catch (reason) {
			error = reason instanceof Error ? reason.message : 'This project could not be loaded.';
		} finally {
			loading = false;
		}
	});

	function selectView(view: View): void {
		activeView = view;
		void goto(`/projects/${project?.id ?? page.params.id}?view=${view}`);
	}

	function prettyDate(task: Task): string {
		const value = task.due_date ?? task.target_release_date ?? task.start_date;
		return value
			? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
			: '';
	}

	let canManage = $derived(
		project !== null && ['GROVE_ADMIN', 'OWNER', 'MANAGER'].includes(project.role)
	);
	let visibleTasks = $derived(
		tasks.filter((task) => {
			if (gateFilter !== 'all' && String(task.gate?.id) !== gateFilter) return false;
			if (statusFilter === 'open') return task.status === 'OPEN';
			if (statusFilter === 'mined') return task.status === 'CLAIMED' || task.status === 'IN_PROGRESS';
			if (statusFilter === 'review') return task.status === 'IN_REVIEW';
			if (statusFilter === 'blocked') return task.is_blocked;
			if (statusFilter === 'completed') return task.status === 'COMPLETED';
			return true;
		})
	);
</script>

<svelte:head>
	<title>{project?.name ?? 'Project'} · DeleGate</title>
</svelte:head>

<div class="workspace-page">
	{#if loading}
		<p class="muted" aria-live="polite">Loading project…</p>
	{:else if error}
		<div class="error-banner" role="alert">{error}</div>
		<a class="btn btn-ghost" href="/projects">Back to Projects</a>
	{:else if project}
		<header class="workspace-hero">
			<div>
				<h1>{project.name}</h1>
				<p>{project.description || 'Mission-critical project workspace.'}</p>
			</div>
			{#if canManage}
				<div class="hero-actions">
					<button class="btn btn-quiet" type="button">Add gate</button>
					<button class="btn" type="button">New task <kbd>C</kbd></button>
				</div>
			{:else}
				<dl class="hero-stats compact-stats">
					<div><dt>{visibleTasks.filter((task) => task.status === 'OPEN').length}</dt><dd>Open to mine</dd></div>
					<div><dt>{visibleTasks.filter((task) => task.status !== 'COMPLETED').length}</dt><dd>In your queue</dd></div>
				</dl>
			{/if}
		</header>

		<section class="project-progress" aria-label="Project progress">
			<p>{project.progress_percent}% of the project is complete</p>
			<div class="thin-progress"><span style={`width:${project.progress_percent}%`}></span><i style={`left:${project.progress_percent}%`}></i></div>
		</section>

		<ol class="stage-timeline">
			{#each gates as gate, index (gate.id)}
				<li class={gate.is_passed ? 'is-cleared' : gate.is_unlocked ? 'is-open' : ''}>
					<div class="stage-track"><span class="stage-node"><svg class="ico"><use href={gate.is_passed ? '#i-check' : gate.is_unlocked ? '#i-lock-open' : '#i-lock'} /></svg></span></div>
					<span class="stage-name">G{index + 1}</span>
					<strong>{gate.name}</strong>
					<p>{gate.is_passed ? 'Cleared' : gate.is_unlocked ? 'Open for mining' : `Opens when G${index} clears`}</p>
					{#if gate.exit_criteria}<p class="stage-exit">Exit: {gate.exit_criteria}</p>{/if}
					<span class="stage-count mono">{gate.completed_count ?? 0}/{gate.task_count ?? 0} done</span>
					{#if gate.is_unlocked && canManage}<button class="btn btn-sm btn-quiet clear-gate" type="button">Clear gate</button>{/if}
				</li>
			{/each}
		</ol>

		<nav class="view-capsule" aria-label="Project views">
			{#each views as view}
				<button type="button" class={activeView === view.id ? 'active' : ''} onclick={() => selectView(view.id)}>
					{view.label}
					{#if view.id === 'board'}<span>{tasks.length}</span>{/if}
				</button>
			{/each}
		</nav>

		<div class="miners-bar">
			<svg class="ico" aria-hidden="true"><use href="#i-user" /></svg>
			<strong>Active Miners</strong>
			<span>{project.name}</span>
		</div>

		<nav class="ledger-filter-bar" aria-label="Task status">
			<div>
				<button type="button" class={statusFilter === 'all' ? 'active' : ''} onclick={() => (statusFilter = 'all')}>All Tasks <span>{tasks.length}</span></button>
				<button type="button" class={statusFilter === 'open' ? 'active' : ''} onclick={() => (statusFilter = 'open')}>Open in Pool</button>
				<button type="button" class={statusFilter === 'mined' ? 'active' : ''} onclick={() => (statusFilter = 'mined')}>Mined / In Progress</button>
				<button type="button" class={statusFilter === 'review' ? 'active' : ''} onclick={() => (statusFilter = 'review')}>In Review</button>
				<button type="button" class={statusFilter === 'blocked' ? 'active' : ''} onclick={() => (statusFilter = 'blocked')}>Blocked</button>
				<button type="button" class={statusFilter === 'completed' ? 'active' : ''} onclick={() => (statusFilter = 'completed')}>Completed</button>
			</div>
			<label>Gate:
				<select class="select" bind:value={gateFilter}>
					<option value="all">All gates</option>
					{#each gates as gate, index (gate.id)}
						<option value={gate.id}>G{index + 1} {gate.name}</option>
					{/each}
				</select>
			</label>
		</nav>

		<ul class="ledger-groups">
			{#each gates as gate, gateIndex (gate.id)}
				{#if visibleTasks.filter((task) => task.gate?.id === gate.id).length}
					<li>
						<div class="ledger-group-head">
							<strong>G{gateIndex + 1} {gate.name}</strong>
							<span>{visibleTasks.filter((task) => task.gate?.id === gate.id).length} tasks</span>
						</div>
						<ul>
							{#each visibleTasks.filter((task) => task.gate?.id === gate.id) as task (task.id)}
								<li class="ledger-row">
									<span class={task.status === 'COMPLETED' ? 'circle-state done' : 'circle-state'}></span>
									<button class="ledger-title" type="button" onclick={() => (selectedTaskId = task.id)}>{task.title}</button>
									<span class="gate-pill">G{gateIndex + 1} {gate.name}</span>
									<span class="gate-pill">{project.name}</span>
									<span class="task-status">{task.status.replace('_', ' ')}</span>
									<span class="assignee">{task.claimed_by ? `Mined by @${task.claimed_by.username}` : 'Open in pool'}</span>
									<span class="prio-bars" data-p={task.priority}><i></i><i></i><i></i></span>
									<span class="mono">{task.effort_points} pts</span>
									<span>{prettyDate(task)}</span>
								</li>
							{/each}
						</ul>
					</li>
				{/if}
			{/each}
		</ul>
	{/if}
</div>

{#if selectedTaskId !== null}
	<TaskDrawer taskId={selectedTaskId} onClose={() => (selectedTaskId = null)} />
{/if}
