<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getPool, claimTask } from '#lib/api/tasks';
	import { getProjectBoard } from '#lib/api/projects';
	import { refreshWorkspace, projectsState, setActiveProject } from '#lib/stores/projects.svelte';
	import { authState } from '#lib/stores/auth.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import type { Task } from '#lib/api/types';
	import TaskDrawer from '#lib/components/TaskDrawer.svelte';

	type View = 'gates' | 'board' | 'sprints' | 'roadmap' | 'calendar' | 'list';

	let loading = $state(true);
	let error = $state('');
	let projectId = $state<number | null>(null);
	let projectName = $state('');
	let projectDescription = $state('');
	let poolTasks = $state<Task[]>([]);
	let queueTasks = $state<Task[]>([]);
	let gates = $state<Awaited<ReturnType<typeof getProjectBoard>>['gates']>([]);
	let activeView = $state<View>('gates');
	let selectedTaskId = $state<number | null>(null);
	let claiming = $state<number | null>(null);
	let queueFilter = $state('all');

	const views: Array<{ id: View; label: string }> = [
		{ id: 'gates', label: 'Stage-Gates' },
		{ id: 'board', label: 'Kanban Board' },
		{ id: 'sprints', label: 'Backlogs & Sprints' },
		{ id: 'roadmap', label: 'Visual Roadmap' },
		{ id: 'calendar', label: 'Calendar' },
		{ id: 'list', label: 'Spreadsheet List' }
	];

	onMount(async () => {
		try {
			await refreshWorkspace();
			if (
				projectsState.groves.some((grove) => grove.role === 'ADMIN') ||
				projectsState.items.some((project) => ['GROVE_ADMIN', 'OWNER', 'MANAGER'].includes(project.role))
			) {
				const first = projectsState.items[0];
				if (first) {
					setActiveProject(first.id);
					await goto(`/projects/${first.id}?view=gates`, { replace: true });
					return;
				}
			}
			const first = projectsState.items[0];
			projectId = first?.id ?? null;
			projectName = first?.name ?? '';
			projectDescription = first?.description ?? '';
			if (first) {
				setActiveProject(first.id);
				const [pool, board] = await Promise.all([
					getPool(first.id),
					getProjectBoard(first.id)
				]);
				poolTasks = pool.filter((task) => task.status === 'OPEN' && !task.claimed_by);
				queueTasks = pool.filter((task) => task.claimed_by?.id === authState.me?.user.id);
				gates = board.gates;
			}
		} catch (reason) {
			error = reason instanceof Error ? reason.message : 'Workspace could not be loaded.';
		} finally {
			loading = false;
		}
	});

	function selectView(view: View): void {
		activeView = view;
		if (view !== 'gates') {
			void goto(projectId ? `/projects/${projectId}?view=${view}` : '/projects');
		}
	}

	function prettyDate(task: Task): string {
		const value = task.due_date ?? task.target_release_date ?? task.start_date;
		return value
			? new Date(`${value}T00:00:00`).toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
			: '';
	}

	async function mine(task: Task): Promise<void> {
		claiming = task.id;
		try {
			await claimTask(task.id);
			poolTasks = poolTasks.filter((item) => item.id !== task.id);
			queueTasks = [...queueTasks, { ...task, claimed_by: authState.me?.user ?? null }];
			notify('Task claimed.', 'success');
		} catch (reason) {
			notify(reason instanceof Error ? reason.message : 'Task could not be claimed.', 'error');
		} finally {
			claiming = null;
		}
	}

	let completed = $derived(projectId === null ? 0 : projectsState.items.find((item) => item.id === projectId)?.completed_count ?? 0);
	let taskCount = $derived(projectId === null ? 0 : projectsState.items.find((item) => item.id === projectId)?.task_count ?? 0);
	let progress = $derived(projectId === null ? 0 : projectsState.items.find((item) => item.id === projectId)?.progress_percent ?? 0);
	let visibleQueue = $derived(
		queueFilter === 'all'
			? queueTasks
			: queueTasks.filter((task) => task.status.toLowerCase().replace('_', '-') === queueFilter)
	);
</script>

<svelte:head>
	<title>Open work · DeleGate</title>
</svelte:head>

<div class="workspace-page">
	{#if loading}
		<p class="muted" aria-live="polite">Loading workspace…</p>
	{:else if error}
		<div class="error-banner" role="alert">{error}</div>
	{:else}
		<header class="workspace-hero">
			<div>
				<h1>{projectName || 'DeleGate Workspace'}</h1>
				<p>{projectDescription || 'Mission-critical cloud delegation engine featuring Stage-Gate governance and collaborative claim mining.'}</p>
			</div>
			<dl class="hero-stats">
				<div><dt>{poolTasks.length}</dt><dd>Open to mine</dd></div>
				<div><dt>{queueTasks.length}</dt><dd>In your queue</dd></div>
				<div><dt>{queueTasks.reduce((sum, task) => sum + task.effort_points, 0)}<small>pts</small></dt><dd>Points in play</dd></div>
				<div><dt>{completed}</dt><dd>Completed by you</dd></div>
			</dl>
		</header>

		<section class="project-progress" aria-label="Project progress">
			<p>{progress}% of the project is complete</p>
			<div class="thin-progress"><span style={`width:${progress}%`}></span><i style={`left:${progress}%`}></i></div>
		</section>

		{#if gates.length}
			<ol class="stage-timeline">
				{#each gates as gate, index (gate.id)}
					<li class={gate.is_passed ? 'is-cleared' : gate.is_unlocked ? 'is-open' : ''}>
						<div class="stage-track">
							<span class="stage-node" aria-hidden="true">
								<svg class="ico"><use href={gate.is_passed ? '#i-check' : gate.is_unlocked ? '#i-lock-open' : '#i-lock'} /></svg>
							</span>
						</div>
						<span class="stage-name">G{index + 1}</span>
						<strong>{gate.name}</strong>
						<p>{gate.is_passed ? 'Cleared' : gate.is_unlocked ? 'Open for mining' : `Opens when G${index} clears`}</p>
						{#if gate.exit_criteria}<p class="stage-exit">Exit: {gate.exit_criteria}</p>{/if}
						<span class="stage-count mono">{gate.completed_count ?? 0}/{gate.task_count ?? 0} done</span>
					</li>
				{/each}
			</ol>
		{/if}

		<nav class="view-capsule" aria-label="Project views">
			{#each views as view}
				<button
					type="button"
					class={activeView === view.id ? 'active' : ''}
					onclick={() => selectView(view.id)}
				>
					{view.label}
					{#if view.id === 'board'}<span> {poolTasks.length}</span>{/if}
				</button>
			{/each}
		</nav>

		<div class="miners-bar">
			<svg class="ico" aria-hidden="true"><use href="#i-user" /></svg>
			<strong>Active Miners</strong>
			<span>{authState.me?.user.full_name || authState.me?.user.username}</span>
		</div>

		<div class="limit-note">
			<strong>Finish what you've started first.</strong>
			<span>You have 1 active task so you can only mine tasks marked multi-claim until yours is approved.</span>
		</div>

		<div class="workspace-columns">
			<section>
				<div class="section-head">
					<h2>Open to mine</h2>
					<p>{poolTasks.length} ready</p>
				</div>
				<ul class="task-ledger">
					{#each poolTasks as task (task.id)}
						<li>
							<span class="prio-bars" data-p={task.priority} aria-label={`Priority ${task.priority}`}><i></i><i></i><i></i></span>
							<div class="ledger-main">
								<button class="ledger-title" type="button" onclick={() => (selectedTaskId = task.id)}>{task.title}</button>
								<p>
									<span class="gate-pill">G{task.gate?.order ?? 1} {task.gate?.name ?? ''}</span>
									<span class="gate-pill">{projectName}</span>
									<span>from @{task.created_by?.username ?? 'team'}</span>
								</p>
							</div>
							<span class="ledger-meta mono">{task.effort_points} pts</span>
							<span class="ledger-meta">{prettyDate(task)}</span>
							<button class="btn btn-sm" type="button" disabled={claiming === task.id} onclick={() => void mine(task)}>
								{claiming === task.id ? 'Mining…' : 'Mine!'}
							</button>
						</li>
					{:else}
						<li class="ledger-empty">No unlocked tasks are waiting in the pool.</li>
					{/each}
				</ul>
			</section>

			<section>
				<div class="section-head">
					<h2>Your queue</h2>
					<p>{queueTasks.length}</p>
				</div>
				<nav class="queue-tabs" aria-label="Queue status">
					{#each [
						['all', 'All Mined'],
						['claimed', 'Claimed'],
						['in-progress', 'In Progress'],
						['in-review', 'In Review'],
						['completed', 'Completed']
					] as tab}
						<button type="button" class={queueFilter === tab[0] ? 'active' : ''} onclick={() => (queueFilter = tab[0])}>{tab[1]}</button>
					{/each}
				</nav>
				<ul class="queue-ledger">
					{#each visibleQueue as task (task.id)}
						<li>
							<button type="button" onclick={() => (selectedTaskId = task.id)}>{task.title}</button>
							<span class="mono">{task.status.replace('_', ' ')}</span>
						</li>
					{:else}
						<li class="ledger-empty">No tasks in this queue.</li>
					{/each}
				</ul>
			</section>
		</div>
	{/if}
</div>

{#if selectedTaskId !== null}
	<TaskDrawer taskId={selectedTaskId} onClose={() => (selectedTaskId = null)} />
{/if}
