<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import {
		addProjectGate,
		addProjectMember,
		addProjectSprint,
		getProject,
		getProjectBoard,
		getProjectMembers,
		getProjectSprints,
		removeProjectMember
	} from '#lib/api/projects';
	import { createTask, passGate, updateTask, updateTaskStatus } from '#lib/api/tasks';
	import { getSettings } from '#lib/api/settings';
	import { messageFromError } from '#lib/api/form-errors';
	import type {
		Gate,
		GatePassResponse,
		ProjectBoard,
		ProjectMember,
		ProjectMembersResponse,
		ProjectRole,
		ProjectSummary,
		Priority,
		Sprint,
		Task,
		TaskDetail,
		TaskStatus
	} from '#lib/api/types';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import FieldErrors from '#lib/components/FieldErrors.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import ProgressBar from '#lib/components/ProgressBar.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import TaskDrawer from '#lib/components/TaskDrawer.svelte';
	import { refreshProjects, setActiveProject } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import { authState } from '#lib/stores/auth.svelte';

	type ProjectTab = 'overview' | 'board' | 'members' | 'gates';
	const projectTabs: { id: ProjectTab; label: string }[] = [
		{ id: 'overview', label: 'Overview' },
		{ id: 'board', label: 'Board' },
		{ id: 'members', label: 'Members' },
		{ id: 'gates', label: 'Gates & Sprints' }
	];

	let project = $state<ProjectSummary | null>(null);
	let projectId = $state<number | null>(null);
	let loading = $state(true);
	let error = $state('');
	let activeTab = $state<ProjectTab>('overview');
	let members = $state<ProjectMembersResponse | null>(null);
	let membersLoading = $state(false);
	let membersError = $state('');
	let gates = $state<Gate[]>([]);
	let gatesLoading = $state(false);
	let gatesError = $state('');
	let gatesLoaded = $state(false);
	let sprints = $state<Sprint[]>([]);
	let sprintsLoaded = $state(false);
	let board = $state<ProjectBoard | null>(null);
	let boardLoading = $state(false);
	let boardError = $state('');
	let boardLoaded = $state(false);
	let boardActionError = $state('');
	let boardSearch = $state('');
	let boardGateFilter = $state('all');
	let boardBlockedFilter = $state<'all' | 'blocked' | 'clear'>('all');
	let boardMineOnly = $state(false);
	let busyActionForTask = $state<number | null>(null);
	let selectedTaskId = $state<number | null>(null);
	let taskModalOpen = $state(false);
	let taskCreateError = $state<unknown>(null);
	let taskCreateBusy = $state(false);
	let taskSettingsError = $state('');
	let defaultPriority = $state<Priority>('MED');
	let newTask = $state({
		title: '',
		description: '',
		priority: 'MED' as Priority,
		effort_points: 3,
		gate_id: 0,
		sprint_id: null as number | null,
		start_date: '',
		due_date: '',
		target_release_date: '',
		is_multiclaimable: false
	});
	let addMemberError = $state<unknown>(null);
	let gateFormError = $state<unknown>(null);
	let sprintFormError = $state<unknown>(null);
	let addMemberBusy = $state(false);
	let gateFormBusy = $state(false);
	let sprintFormBusy = $state(false);
	let memberUsername = $state('');
	let memberRole = $state<'MANAGER' | 'MEMBER'>('MEMBER');
	let gateName = $state('');
	let gateCriteria = $state('');
	let gateTargetDate = $state('');
	let sprintName = $state('');
	let sprintGoal = $state('');
	let sprintStart = $state('');
	let sprintEnd = $state('');
	let createGateOpen = $state(false);
	let createSprintOpen = $state(false);
	let memberToRemove = $state<ProjectMember | null>(null);
	let gateToPass = $state<Gate | null>(null);

	let canManage = $derived(
		project !== null && ['GROVE_ADMIN', 'OWNER', 'MANAGER'].includes(project.role)
	);
	let canAppointManager = $derived(project?.role === 'GROVE_ADMIN');
	let filteredColumns = $derived(
		(board?.columns ?? []).map((column) => {
			const tasks = column.tasks.filter((task) => {
				if (boardGateFilter !== 'all' && String(task.gate?.id) !== boardGateFilter) return false;
				if (boardBlockedFilter === 'blocked' && !task.is_blocked) return false;
				if (boardBlockedFilter === 'clear' && task.is_blocked) return false;
				if (boardMineOnly && task.claimed_by?.id !== authState.me?.user.id) return false;
				const search = boardSearch.trim().toLocaleLowerCase();
				if (
					search &&
					!`${task.title} ${task.description} ${task.claimed_by?.full_name ?? ''} ${task.gate?.name ?? ''}`
						.toLocaleLowerCase()
						.includes(search)
				) return false;
				return true;
			});
			return {
				...column,
				tasks,
				count: tasks.length,
				effort_points: tasks.reduce((sum, task) => sum + task.effort_points, 0)
			};
		})
	);

	onMount(async () => {
		const id = Number(page.params.id);
		if (!Number.isSafeInteger(id) || id < 1) {
			error = 'The project ID is invalid.';
			loading = false;
			return;
		}
		projectId = id;
		try {
			project = await getProject(id);
			setActiveProject(id);
			void getSettings().then((settings) => {
				defaultPriority = settings.default_priority;
				newTask.priority = settings.default_priority;
			}).catch((reason: unknown) => {
				taskSettingsError = messageFromError(reason, 'Default priority could not be loaded.');
			});
		} catch (reason) {
			error = messageFromError(reason, 'This project could not be loaded.');
		} finally {
			loading = false;
		}
	});

	async function selectTab(tab: ProjectTab): Promise<void> {
		activeTab = tab;
		if (tab === 'board' && !boardLoaded && !boardLoading) await loadBoard();
		if (tab === 'members' && !members && !membersLoading) await loadMembers();
		if (tab === 'gates' && (!gatesLoaded || !sprintsLoaded) && !gatesLoading) await loadGates();
	}

	function navigateTabs(event: KeyboardEvent, current: ProjectTab): void {
		const currentIndex = projectTabs.findIndex((tab) => tab.id === current);
		let nextIndex = currentIndex;
		if (event.key === 'ArrowRight') nextIndex = (currentIndex + 1) % projectTabs.length;
		else if (event.key === 'ArrowLeft') nextIndex = (currentIndex - 1 + projectTabs.length) % projectTabs.length;
		else if (event.key === 'Home') nextIndex = 0;
		else if (event.key === 'End') nextIndex = projectTabs.length - 1;
		else return;
		event.preventDefault();
		const nextTab = projectTabs[nextIndex];
		void selectTab(nextTab.id);
		document.getElementById(`project-tab-${nextTab.id}`)?.focus();
	}

	async function loadMembers(): Promise<void> {
		if (projectId === null) return;
		membersLoading = true;
		membersError = '';
		try {
			members = await getProjectMembers(projectId);
		} catch (reason) {
			membersError = messageFromError(reason, 'Project members could not be loaded.');
		} finally {
			membersLoading = false;
		}
	}

	async function loadGates(): Promise<void> {
		if (projectId === null) return;
		gatesLoading = true;
		gatesError = '';
		try {
			const [projectBoard, projectSprints] = await Promise.all([
				getProjectBoard(projectId),
				getProjectSprints(projectId)
			]);
			board = projectBoard;
			boardLoaded = true;
			gates = projectBoard.gates;
			sprints = projectSprints;
			gatesLoaded = true;
			sprintsLoaded = true;
		} catch (reason) {
			gatesError = messageFromError(reason, 'Project gates could not be loaded.');
		} finally {
			gatesLoading = false;
		}
	}

	async function loadBoard(): Promise<void> {
		if (projectId === null) return;
		boardLoading = true;
		boardError = '';
		try {
			board = await getProjectBoard(projectId);
			gates = board.gates;
			gatesLoaded = true;
			boardLoaded = true;
		} catch (reason) {
			boardError = messageFromError(reason, 'The project board could not be loaded.');
		} finally {
			boardLoading = false;
		}
	}

	function openTaskForm(): void {
		taskCreateError = null;
		newTask = {
			title: '',
			description: '',
			priority: defaultPriority,
			effort_points: 3,
			gate_id: gates[0]?.id ?? 0,
			sprint_id: null,
			start_date: '',
			due_date: '',
			target_release_date: '',
			is_multiclaimable: false
		};
		taskModalOpen = true;
		if (!sprintsLoaded && projectId !== null) {
			void getProjectSprints(projectId).then((values) => {
				sprints = values;
				sprintsLoaded = true;
			}).catch((reason: unknown) => {
				taskCreateError = reason;
			});
		}
	}

	async function submitTask(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (projectId === null) return;
		taskCreateBusy = true;
		taskCreateError = null;
		let created: Task;
		try {
			created = await createTask(projectId, {
				title: newTask.title,
				description: newTask.description,
				priority: newTask.priority,
				effort_points: Number(newTask.effort_points),
				gate_id: Number(newTask.gate_id),
				start_date: newTask.start_date || null,
				due_date: newTask.due_date || null,
				target_release_date: newTask.target_release_date || null,
				is_multiclaimable: newTask.is_multiclaimable
			});
		} catch (reason) {
			taskCreateError = reason;
			return;
		} finally {
			taskCreateBusy = false;
		}

		taskModalOpen = false;
		let sprintAssignmentFailed = false;
		if (newTask.sprint_id !== null) {
			try {
				await updateTask(created.id, { sprint_id: newTask.sprint_id });
			} catch (reason) {
				sprintAssignmentFailed = true;
				notify(
					`Task created, but its sprint could not be assigned: ${messageFromError(reason, 'Sprint assignment failed.')}`,
					'error'
				);
			}
		}
		try {
			await Promise.all([loadBoard(), loadGates(), refreshProjects()]);
		} catch (reason) {
			notify(
				`Task created, but workspace data could not be refreshed: ${messageFromError(reason, 'refresh failed.')}`,
				'warning'
			);
		}
		if (!sprintAssignmentFailed) notify('Task created.', 'success');
	}

	function replaceTask(updated: Task | TaskDetail): void {
		if (!board) return;
		const columns = board.columns.map((column) => ({
			...column,
			tasks: column.tasks.filter((task) => task.id !== updated.id)
		}));
		const target = columns.find((column) => column.status === updated.status);
		if (target) target.tasks = [...target.tasks, updated];
		for (const column of columns) {
			column.count = column.tasks.length;
			column.effort_points = column.tasks.reduce((sum, task) => sum + task.effort_points, 0);
		}
		board = { ...board, columns };
	}

	async function quickStatus(task: Task, status: TaskStatus): Promise<void> {
		if (!board) return;
		const previous = board;
		boardActionError = '';
		busyActionForTask = task.id;
		replaceTask({ ...task, status });
		try {
			await updateTaskStatus(task.id, status);
		} catch (reason) {
			board = previous;
			boardActionError = messageFromError(reason, 'Status transition was rejected.');
			notify(boardActionError, 'error');
			await loadBoard();
			busyActionForTask = null;
			return;
		}
		try {
			await Promise.all([loadBoard(), refreshProjects()]);
		} catch (reason) {
			notify(
				`Status saved, but project totals could not be refreshed: ${messageFromError(reason, 'refresh failed.')}`,
				'warning'
			);
		} finally {
			busyActionForTask = null;
		}
	}

	async function handleDrawerUpdate(updated: TaskDetail): Promise<void> {
		replaceTask(updated);
		try {
			await Promise.all([loadBoard(), refreshProjects()]);
		} catch (reason) {
			notify(
				`Task change saved, but project totals could not be refreshed: ${messageFromError(reason, 'refresh failed.')}`,
				'warning'
			);
		}
	}

	async function handleDrawerDelete(_taskId: number): Promise<void> {
		selectedTaskId = null;
		try {
			await Promise.all([loadBoard(), refreshProjects()]);
		} catch (reason) {
			notify(
				`Task deleted, but project totals could not be refreshed: ${messageFromError(reason, 'refresh failed.')}`,
				'warning'
			);
		}
	}

	function canChangeTaskStatus(task: Task): boolean {
		return canManage || task.claimed_by?.id === authState.me?.user.id;
	}

	function boardStatusOptions(task: Task): TaskStatus[] {
		const options: TaskStatus[] = ['OPEN', 'CLAIMED', 'IN_PROGRESS', 'IN_REVIEW'];
		if (task.status === 'COMPLETED' || (canManage && task.status === 'IN_REVIEW')) {
			options.push('COMPLETED');
		}
		return options;
	}

	async function submitMember(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (projectId === null) return;
		addMemberBusy = true;
		addMemberError = null;
		try {
			await addProjectMember(projectId, {
				username: memberUsername,
				role: memberRole
			});
			memberUsername = '';
			await loadMembers();
			notify('Project membership saved.', 'success');
		} catch (reason) {
			addMemberError = reason;
		} finally {
			addMemberBusy = false;
		}
	}

	async function confirmRemoveMember(): Promise<void> {
		if (projectId === null || !memberToRemove) return;
		try {
			await removeProjectMember(projectId, memberToRemove.user.id);
			const name = memberToRemove.user.username;
			memberToRemove = null;
			await loadMembers();
			notify(`${name} removed from the project.`, 'success');
		} catch (reason) {
			notify(messageFromError(reason, 'Project member could not be removed.'), 'error');
		}
	}

	async function submitGate(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (projectId === null) return;
		gateFormBusy = true;
		gateFormError = null;
		try {
			await addProjectGate(projectId, {
				name: gateName,
				exit_criteria: gateCriteria,
				target_date: gateTargetDate || null
			});
			gateName = '';
			gateCriteria = '';
			gateTargetDate = '';
			createGateOpen = false;
			await loadGates();
			notify('Gate created.', 'success');
		} catch (reason) {
			gateFormError = reason;
		} finally {
			gateFormBusy = false;
		}
	}

	async function submitSprint(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (projectId === null) return;
		sprintFormBusy = true;
		sprintFormError = null;
		try {
			await addProjectSprint(projectId, {
				name: sprintName,
				goal: sprintGoal,
				start_date: sprintStart || null,
				end_date: sprintEnd || null
			});
			await loadGates();
			sprintName = '';
			sprintGoal = '';
			sprintStart = '';
			sprintEnd = '';
			createSprintOpen = false;
			notify('Sprint created.', 'success');
		} catch (reason) {
			sprintFormError = reason;
		} finally {
			sprintFormBusy = false;
		}
	}

	async function confirmPassGate(): Promise<void> {
		if (!gateToPass) return;
		const gate = gateToPass;
		try {
			const result: GatePassResponse = await passGate(gate.id);
			gateToPass = null;
			await loadGates();
			if (projectId !== null) {
				project = await getProject(projectId);
				await refreshProjects();
			}
			notify(
				result.next_gate_unlocked
					? `“${gate.name}” passed. The next gate is unlocked.`
					: `“${gate.name}” passed.`,
				'success'
			);
		} catch (reason) {
			notify(messageFromError(reason, 'The gate could not be passed.'), 'error');
		}
	}

	function readyToPass(gate: Gate): boolean {
		return (
			gate.is_unlocked &&
			!gate.is_passed &&
			(gate.task_count ?? 0) > 0 &&
			gate.completed_count === gate.task_count
		);
	}

	function roleTone(role: ProjectRole): 'accent' | 'neutral' {
		return role === 'MEMBER' ? 'neutral' : 'accent';
	}
</script>

<svelte:head>
	<title>{project?.name ?? 'Project'} · DeleGate</title>
</svelte:head>

<div class="page">
{#if loading}
	<LoadingSkeleton rows={3} />
{:else if error || !project}
	<div class="not-found">
		<ErrorBanner message={error || 'This project could not be loaded.'} />
		<a class="btn btn-quiet" href="/projects">Back to Projects</a>
	</div>
{:else}
	<header class="project-head">
		<div class="project-heading">
			<a class="eyebrow back-link" href="/projects">Projects / {project.grove?.name ?? 'Workspace'}</a>
			<h1 class="page-title">{project.name}</h1>
			<p class="page-sub">{project.description || 'No description provided.'}</p>
		</div>
		<div class="project-meta">
			<StatusBadge label={project.role.replace('_', ' ')} tone={roleTone(project.role)} />
			<span class="hint">{project.completed_count} / {project.task_count} tasks complete</span>
		</div>
	</header>

	<section class="project-progress sheet-section">
		<div class="progress-label">
			<span class="eyebrow">Project progress</span>
			<strong>{project.progress_percent}%</strong>
		</div>
		<ProgressBar value={project.progress_percent} label={`${project.name} progress`} />
	</section>

	<div class="project-tabs" aria-label="Project sections" aria-orientation="horizontal" role="tablist">
		{#each projectTabs as tab (tab.id)}
			<button
				id={`project-tab-${tab.id}`}
				class={activeTab === tab.id ? 'project-tab active' : 'project-tab'}
				type="button"
				role="tab"
				aria-selected={activeTab === tab.id}
				tabindex={activeTab === tab.id ? 0 : -1}
				aria-controls="project-tab-panel"
				onclick={() => void selectTab(tab.id)}
				onkeydown={(event) => navigateTabs(event, tab.id)}
			>
				{tab.label}
			</button>
		{/each}
	</div>

	<div id="project-tab-panel" class="tab-panel" role="tabpanel" aria-labelledby={`project-tab-${activeTab}`}>
		{#if activeTab === 'overview'}
			<div class="overview-grid">
				<section class="sheet-section overview-card">
					<p class="eyebrow">In this project</p>
					<div class="stats-row">
						<div><strong>{project.task_count}</strong><span>Tasks</span></div>
						<div><strong>{project.completed_count}</strong><span>Completed</span></div>
						<div><strong>{project.progress_percent}%</strong><span>Progress</span></div>
					</div>
					<p class="muted">{project.grove?.name ?? 'No Grove associated'}</p>
				</section>
				<section class="sheet-section overview-card">
					<p class="eyebrow">Project access</p>
					<StatusBadge label={project.role.replace('_', ' ')} tone={roleTone(project.role)} />
					<p class="muted">
						{canManage
							? 'You can manage this project, its roster, gates, and sprints.'
							: 'You can view this project and its accessible work.'}
					</p>
					<button class="btn btn-quiet" type="button" onclick={() => void selectTab('members')}>
						View members
					</button>
				</section>
			</div>
		{:else if activeTab === 'board'}
			<div class="board-shell">
				<header class="board-toolbar sheet-section">
					<div class="board-filters">
						<label class="field board-filter">
							<span>Gate</span>
							<select class="select" bind:value={boardGateFilter}>
								<option value="all">All gates</option>
								{#each board?.gates ?? [] as gate (gate.id)}
									<option value={String(gate.id)}>{gate.order}. {gate.name}</option>
								{/each}
							</select>
						</label>
						<label class="field board-filter">
							<span>Blocked</span>
							<select class="select" bind:value={boardBlockedFilter}>
								<option value="all">All tasks</option>
								<option value="blocked">Blocked only</option>
								<option value="clear">Not blocked</option>
							</select>
						</label>
						<label class="field board-search">
							<span>Search</span>
							<input class="input" type="search" bind:value={boardSearch} placeholder="Title, assignee, gate" />
						</label>
						<label class="mine-filter">
							<input type="checkbox" bind:checked={boardMineOnly} />
							<span>Mine</span>
						</label>
					</div>
					{#if canManage}
						<button class="btn" type="button" onclick={openTaskForm}>New Task</button>
					{/if}
				</header>
				{#if boardActionError}<ErrorBanner message={boardActionError} />{/if}
				{#if boardError}
					<ErrorBanner message={boardError} retry={() => void loadBoard()} />
				{:else if boardLoading}
					<LoadingSkeleton rows={5} />
				{:else if board}
					<div class="board-columns" aria-label="Project Kanban board">
						{#each filteredColumns as column (column.status)}
							<section class="board-column" aria-labelledby={`board-heading-${column.status}`}>
								<header class="column-heading">
									<div>
										<h2 id={`board-heading-${column.status}`}>{column.label}</h2>
										<p class="hint mono">{column.status}</p>
									</div>
									<div class="column-totals">
										<StatusBadge label={String(column.count)} tone="accent" />
										<span class="hint">{column.effort_points} pts</span>
									</div>
								</header>
								<div class="column-tasks">
									{#each column.tasks as task (task.id)}
										<article class={task.is_blocked ? 'task-card sheet-section blocked-card' : 'task-card sheet-section'}>
											<div class="task-card-top">
												<StatusBadge label={task.priority} tone={task.priority === 'CRIT' || task.priority === 'HIGH' ? 'warn' : 'neutral'} />
												{#if task.is_blocked}<StatusBadge label="Blocked" tone="danger" />{/if}
											</div>
											<button class="task-title" type="button" onclick={() => (selectedTaskId = task.id)}>
												{task.title}
											</button>
											{#if task.description}<p class="task-excerpt">{task.description}</p>{/if}
											<div class="task-context">
												<StatusBadge label={task.gate?.name ?? 'No gate'} tone={task.gate?.is_unlocked ? 'accent' : 'neutral'} />
												<span class="hint">{task.effort_points} pts</span>
											</div>
											<div class="task-card-footer">
												<span class="assignee" title={task.claimed_by?.full_name ?? 'Unclaimed'}>
													{task.claimed_by?.full_name ?? 'Unclaimed'}
												</span>
												<span class="task-counts" aria-label={`${task.link_count ?? 0} links, ${task.comment_count ?? 0} comments`}>
													<span title="Links">↗ {task.link_count ?? 0}</span>
													<span title="Comments">◌ {task.comment_count ?? 0}</span>
												</span>
											</div>
											{#if canChangeTaskStatus(task)}
												<label class="field quick-status">
													<span class="sr-only">Change status for {task.title}</span>
													<select
														class="select"
														value={task.status}
														disabled={busyActionForTask === task.id}
														onchange={(event) => void quickStatus(task, (event.currentTarget as HTMLSelectElement).value as TaskStatus)}
													>
														{#each boardStatusOptions(task) as status (status)}
															<option value={status}>{status.replace('_', ' ')}</option>
														{/each}
													</select>
												</label>
											{/if}
										</article>
									{:else}
										<p class="column-empty">{boardSearch || boardMineOnly || boardGateFilter !== 'all' || boardBlockedFilter !== 'all' ? 'No matching tasks.' : 'No tasks in this status.'}</p>
									{/each}
								</div>
							</section>
						{/each}
					</div>
				{/if}
			</div>
		{:else if activeTab === 'members'}
			<div class="sheet-section section-panel">
				<header class="section-head">
					<div>
						<p class="eyebrow">Project roster</p>
						<h2>People with access</h2>
					</div>
				</header>
				{#if membersError}
					<ErrorBanner message={membersError} retry={() => void loadMembers()} />
				{:else if membersLoading}
					<LoadingSkeleton rows={3} />
				{:else if members}
					<div class="roster-list">
						<div class="roster-row owner-row">
							<div class="person">
								<strong>{members.owner.full_name}</strong>
								<span class="hint">@{members.owner.username}</span>
							</div>
							<StatusBadge label="OWNER" tone="accent" />
						</div>
						{#each members.members.filter((member) => member.user.id !== members?.owner.id) as member (member.user.id)}
							<div class="roster-row">
								<div class="person">
									<strong>{member.user.full_name}</strong>
									<span class="hint">@{member.user.username}</span>
								</div>
								<div class="roster-actions">
									<StatusBadge label={member.role} tone={member.role === 'MANAGER' ? 'accent' : 'neutral'} />
									{#if canManage && (member.role !== 'MANAGER' || canAppointManager)}
										<button
											class="btn btn-quiet"
											type="button"
											aria-label={`Remove ${member.user.username}`}
											onclick={() => (memberToRemove = member)}
										>
											Remove
										</button>
									{/if}
								</div>
							</div>
						{:else}
							<p class="hint roster-empty">The owner is the only listed project member.</p>
						{/each}
					</div>
				{:else}
					<EmptyState
						title="Roster unavailable"
						description="The member list could not be retrieved."
					/>
				{/if}

				{#if canManage}
					<form class="member-form" onsubmit={submitMember}>
						<h3>Add or update a member</h3>
						{#if addMemberError}
							<ErrorBanner message={messageFromError(addMemberError, 'Membership could not be saved.')} />
						{/if}
						<div class="member-form-fields">
							<div class="field">
								<label for="project-member-username">Username</label>
								<input id="project-member-username" class="input" bind:value={memberUsername} required autocomplete="off" />
								<FieldErrors error={addMemberError} field="user" />
							</div>
							<div class="field">
								<label for="project-member-role">Role</label>
								<select id="project-member-role" class="select" bind:value={memberRole}>
									<option value="MEMBER">Member</option>
									{#if canAppointManager}<option value="MANAGER">Manager</option>{/if}
								</select>
								<FieldErrors error={addMemberError} field="role" />
							</div>
							<button class="btn" type="submit" disabled={addMemberBusy}>
								{addMemberBusy ? 'Saving…' : 'Save member'}
							</button>
						</div>
						{#if !canAppointManager}
							<p class="hint">Only a Grove Admin can appoint or remove a Project Manager.</p>
						{/if}
					</form>
				{/if}
			</div>
		{:else}
			<div class="sheet-section section-panel">
				<header class="section-head">
					<div>
						<p class="eyebrow">Delivery stages</p>
						<h2>Gates & Sprints</h2>
					</div>
					{#if canManage}
						<div class="section-actions">
							<button class="btn btn-quiet" type="button" onclick={() => (createGateOpen = true)}>Create Gate</button>
							<button class="btn" type="button" onclick={() => (createSprintOpen = true)}>Create Sprint</button>
						</div>
					{/if}
				</header>
				{#if gatesError}
					<ErrorBanner message={gatesError} retry={() => void loadGates()} />
				{:else if gatesLoading}
					<LoadingSkeleton rows={3} />
				{:else}
					{#if gates.length}
						<div class="gate-list">
							{#each gates as gate (gate.id)}
								<article class="gate-card">
									<div class="gate-main">
										<div class="gate-title">
											<span class="gate-order">GATE {gate.order}</span>
											<h3>{gate.name}</h3>
										</div>
										<div class="gate-meta">
											<StatusBadge
												label={gate.is_passed ? 'Passed' : gate.is_unlocked ? 'Unlocked' : 'Locked'}
												tone={gate.is_passed ? 'good' : gate.is_unlocked ? 'accent' : 'neutral'}
											/>
											{#if gate.target_date}<span class="hint">Target {gate.target_date}</span>{/if}
											{#if gate.task_count !== undefined}
												<span class="hint">{gate.completed_count ?? 0} / {gate.task_count} tasks complete</span>
											{/if}
										</div>
										{#if gate.exit_criteria}
											<p class="gate-criteria">{gate.exit_criteria}</p>
										{/if}
									</div>
									{#if canManage && gate.is_unlocked && !gate.is_passed}
										<button
											class="btn btn-quiet"
											type="button"
											disabled={!readyToPass(gate)}
											title={readyToPass(gate) ? 'Pass this gate' : 'All tasks in this gate must be completed first.'}
											onclick={() => (gateToPass = gate)}
										>
											Pass Gate
										</button>
									{/if}
								</article>
							{/each}
						</div>
						<p class="api-gap-note">
							Gate exit criteria can be submitted when creating a gate, but the current API does not include that field in gate responses.
						</p>
					{:else}
						<EmptyState title="No gates yet" description="Create the first delivery gate for this project." />
					{/if}

					<div class="sprint-section">
						<div class="sprint-heading">
							<div>
								<p class="eyebrow">Time-boxed work</p>
								<h3>Sprints</h3>
							</div>
						</div>
						{#if sprints.length}
							<div class="sprint-list">
								{#each sprints as sprint (sprint.id)}
									<article class="sprint-card">
										<div>
											<h4>{sprint.name}</h4>
											<p class="muted">{sprint.goal || 'No sprint goal provided.'}</p>
										</div>
										<div class="sprint-dates">
											<span class="hint">{sprint.start_date ?? 'No start'} – {sprint.end_date ?? 'No end'}</span>
											<StatusBadge label={sprint.is_active ? 'Active' : 'Inactive'} tone={sprint.is_active ? 'accent' : 'neutral'} />
										</div>
									</article>
								{/each}
							</div>
						{:else}
							<EmptyState
								title={sprintsLoaded ? 'No sprints yet' : 'Sprints could not be loaded'}
								description={sprintsLoaded ? 'Create a sprint to organize the work into a time-boxed cycle.' : 'The sprint list has not loaded.'}
							/>
						{/if}
					</div>
				{/if}
			</div>
		{/if}
	</div>
{/if}
</div>

{#if createGateOpen}
	<Modal
		title="Create a gate"
		description="Add a delivery checkpoint to this project."
		onClose={() => (createGateOpen = false)}
	>
		<form class="form-stack" onsubmit={submitGate}>
			{#if gateFormError}<ErrorBanner message={messageFromError(gateFormError, 'Gate could not be created.')} />{/if}
			<div class="field">
				<label for="gate-name">Name</label>
				<input id="gate-name" class="input" bind:value={gateName} required maxlength="150" data-initial-focus />
				<FieldErrors error={gateFormError} field="name" />
			</div>
			<div class="field">
				<label for="gate-criteria">Exit criteria <span class="hint">Optional</span></label>
				<textarea id="gate-criteria" class="textarea" bind:value={gateCriteria} maxlength="255"></textarea>
				<FieldErrors error={gateFormError} field="exit_criteria" />
			</div>
			<div class="field">
				<label for="gate-target">Target date <span class="hint">Optional</span></label>
				<input id="gate-target" class="input" type="date" bind:value={gateTargetDate} />
				<FieldErrors error={gateFormError} field="target_date" />
			</div>
			<div class="form-actions">
				<button class="btn btn-quiet" type="button" onclick={() => (createGateOpen = false)}>Cancel</button>
				<button class="btn" type="submit" disabled={gateFormBusy}>{gateFormBusy ? 'Creating…' : 'Create Gate'}</button>
			</div>
		</form>
	</Modal>
{/if}

{#if createSprintOpen}
	<Modal
		title="Create a sprint"
		description="Set a goal and optional date range for the sprint."
		onClose={() => (createSprintOpen = false)}
	>
		<form class="form-stack" onsubmit={submitSprint}>
			{#if sprintFormError}<ErrorBanner message={messageFromError(sprintFormError, 'Sprint could not be created.')} />{/if}
			<div class="field">
				<label for="sprint-name">Name</label>
				<input id="sprint-name" class="input" bind:value={sprintName} required maxlength="150" data-initial-focus />
				<FieldErrors error={sprintFormError} field="name" />
			</div>
			<div class="field">
				<label for="sprint-goal">Goal <span class="hint">Optional</span></label>
				<textarea id="sprint-goal" class="textarea" bind:value={sprintGoal} maxlength="255"></textarea>
				<FieldErrors error={sprintFormError} field="goal" />
			</div>
			<div class="date-fields">
				<div class="field">
					<label for="sprint-start">Start date</label>
					<input id="sprint-start" class="input" type="date" bind:value={sprintStart} />
					<FieldErrors error={sprintFormError} field="start_date" />
				</div>
				<div class="field">
					<label for="sprint-end">End date</label>
					<input id="sprint-end" class="input" type="date" bind:value={sprintEnd} />
					<FieldErrors error={sprintFormError} field="end_date" />
				</div>
			</div>
			<div class="form-actions">
				<button class="btn btn-quiet" type="button" onclick={() => (createSprintOpen = false)}>Cancel</button>
				<button class="btn" type="submit" disabled={sprintFormBusy}>{sprintFormBusy ? 'Creating…' : 'Create Sprint'}</button>
			</div>
		</form>
	</Modal>
{/if}

{#if taskModalOpen}
	<Modal title="Create a task" description="Add work to a gate in this project." onClose={() => (taskModalOpen = false)}>
		<form class="form-stack" onsubmit={submitTask}>
			{#if taskCreateError}
				<ErrorBanner message={messageFromError(taskCreateError, 'Task could not be created.')} />
			{/if}
			{#if taskSettingsError}
				<p class="hint">Using MED priority because the account default was unavailable: {taskSettingsError}</p>
			{:else}
				<p class="hint">Default priority: {defaultPriority}</p>
			{/if}
			<div class="field">
				<label for="new-task-title">Title</label>
				<input id="new-task-title" class="input" bind:value={newTask.title} required maxlength="200" data-initial-focus />
				<FieldErrors error={taskCreateError} field="title" />
			</div>
			<div class="field">
				<label for="new-task-description">Description <span class="hint">Optional</span></label>
				<textarea id="new-task-description" class="textarea" bind:value={newTask.description}></textarea>
				<FieldErrors error={taskCreateError} field="description" />
			</div>
			<div class="form-grid">
				<div class="field">
					<label for="new-task-priority">Priority</label>
					<select id="new-task-priority" class="select" bind:value={newTask.priority}>
						<option value="LOW">LOW</option><option value="MED">MED</option><option value="HIGH">HIGH</option><option value="CRIT">CRIT</option>
					</select>
					<FieldErrors error={taskCreateError} field="priority" />
				</div>
				<div class="field">
					<label for="new-task-effort">Effort points</label>
					<input id="new-task-effort" class="input" type="number" min="1" step="1" bind:value={newTask.effort_points} required />
					<FieldErrors error={taskCreateError} field="effort_points" />
				</div>
			</div>
			<div class="form-grid">
				<div class="field">
					<label for="new-task-gate">Gate</label>
					<select id="new-task-gate" class="select" bind:value={newTask.gate_id} required>
						{#each board?.gates ?? [] as gate (gate.id)}
							<option value={gate.id}>{gate.order}. {gate.name}{gate.is_unlocked ? '' : ' · Locked'}</option>
						{/each}
					</select>
					<FieldErrors error={taskCreateError} field="gate_id" />
				</div>
				<div class="field">
					<label for="new-task-sprint">Sprint <span class="hint">Optional</span></label>
					<select id="new-task-sprint" class="select" bind:value={newTask.sprint_id}>
						<option value={null}>No sprint</option>
						{#each sprints as sprint (sprint.id)}
							<option value={sprint.id}>{sprint.name}</option>
						{/each}
					</select>
					<FieldErrors error={taskCreateError} field="sprint_id" />
				</div>
			</div>
			<p class="hint">Sprint association uses the task edit endpoint after creation; the create endpoint only accepts a gate.</p>
			<div class="date-fields">
				<div class="field"><label for="new-task-start">Start date</label><input id="new-task-start" class="input" type="date" bind:value={newTask.start_date} /><FieldErrors error={taskCreateError} field="start_date" /></div>
				<div class="field"><label for="new-task-due">Due date</label><input id="new-task-due" class="input" type="date" bind:value={newTask.due_date} /><FieldErrors error={taskCreateError} field="due_date" /></div>
			</div>
			<div class="field"><label for="new-task-release">Target release date</label><input id="new-task-release" class="input" type="date" bind:value={newTask.target_release_date} /><FieldErrors error={taskCreateError} field="target_release_date" /></div>
			<label class="check-row"><input type="checkbox" bind:checked={newTask.is_multiclaimable} /><span>Allow multiclaim</span></label>
			<div class="form-actions">
				<button class="btn btn-quiet" type="button" onclick={() => (taskModalOpen = false)}>Cancel</button>
				<button class="btn" type="submit" disabled={taskCreateBusy}>{taskCreateBusy ? 'Creating…' : 'Create Task'}</button>
			</div>
		</form>
	</Modal>
{/if}

{#if selectedTaskId !== null}
	{#key selectedTaskId}
		<TaskDrawer
			taskId={selectedTaskId}
			onClose={() => (selectedTaskId = null)}
			onUpdated={handleDrawerUpdate}
			onDeleted={handleDrawerDelete}
		/>
	{/key}
{/if}

{#if memberToRemove}
	<ConfirmDialog
		title="Remove project member?"
		description={`Remove @${memberToRemove.user.username} from ${project?.name ?? 'this project'}?`}
		confirmLabel="Remove member"
		tone="danger"
		onClose={() => (memberToRemove = null)}
		onConfirm={confirmRemoveMember}
	/>
{/if}

{#if gateToPass}
	<ConfirmDialog
		title="Pass this gate?"
		description={`Pass “${gateToPass.name}” and unlock the next gate when available?`}
		confirmLabel="Pass Gate"
		onClose={() => (gateToPass = null)}
		onConfirm={confirmPassGate}
	/>
{/if}

<style>
	.project-head,
	.project-meta,
	.progress-label,
	.project-tabs,
	.section-head,
	.section-actions,
	.gate-card,
	.gate-meta,
	.gate-title,
	.roster-row,
	.roster-actions,
	.person,
	.member-form-fields,
	.form-actions,
	.sprint-heading,
	.sprint-card,
	.date-fields {
		display: flex;
	}

	.project-head,
	.section-head,
	.gate-card,
	.sprint-heading,
	.sprint-card {
		align-items: center;
		justify-content: space-between;
		gap: 18px;
	}

	.project-head {
		align-items: end;
		margin-bottom: 20px;
	}

	.back-link {
		display: inline-block;
		margin-bottom: 9px;
	}

	.project-meta {
		align-items: end;
		flex-direction: column;
		gap: 7px;
	}

	.project-progress {
		display: grid;
		gap: 12px;
		margin-bottom: 20px;
	}

	.progress-label {
		align-items: center;
		justify-content: space-between;
	}

	.progress-label strong {
		font: 700 var(--fs-md) / 1 var(--font-display);
	}

	.project-tabs {
		gap: 4px;
		overflow-x: auto;
		border-bottom: 1px solid var(--line);
	}

	.project-tab {
		position: relative;
		min-height: 42px;
		padding: 0 14px;
		border: 0;
		background: transparent;
		color: var(--ink-2);
		font: 600 var(--fs-sm) / 1.2 var(--font-display);
		white-space: nowrap;
	}

	.project-tab:hover,
	.project-tab.active {
		color: var(--accent);
	}

	.project-tab.active::after {
		position: absolute;
		right: 10px;
		bottom: -1px;
		left: 10px;
		height: 2px;
		background: var(--accent);
		content: '';
	}

	.tab-panel {
		padding-top: 20px;
	}

	.overview-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 14px;
	}

	.overview-card {
		display: grid;
		align-content: start;
		gap: 17px;
	}

	.stats-row {
		display: grid;
		grid-template-columns: repeat(3, 1fr);
		gap: 8px;
	}

	.stats-row div {
		display: grid;
		gap: 3px;
	}

	.stats-row strong {
		font: 700 var(--fs-xl) / 1.1 var(--font-display);
	}

	.stats-row span {
		color: var(--ink-2);
		font-size: var(--fs-xs);
	}

	.board-shell {
		display: grid;
		gap: 13px;
	}

	.board-toolbar {
		display: flex;
		align-items: end;
		justify-content: space-between;
		gap: 14px;
		padding: 14px;
	}

	.board-filters,
	.board-filters .field,
	.board-columns,
	.column-heading,
	.column-totals,
	.column-tasks,
	.task-card,
	.task-card-top,
	.task-context,
	.task-card-footer {
		display: flex;
	}

	.board-filters {
		min-width: 0;
		flex: 1;
		align-items: end;
		gap: 10px;
	}

	.board-filters .field {
		min-width: 140px;
		flex-direction: column;
		gap: 5px;
	}

	.board-filters .field span,
	.mine-filter {
		color: var(--ink-2);
		font-size: var(--fs-xs);
	}

	.board-search {
		flex: 1;
	}

	.mine-filter {
		display: inline-flex;
		min-height: 38px;
		align-items: center;
		gap: 7px;
		white-space: nowrap;
	}

	.mine-filter input,
	.check-row input {
		accent-color: var(--accent);
	}

	.board-columns {
		align-items: start;
		gap: 12px;
		overflow-x: auto;
		padding: 1px 2px 12px;
		scroll-snap-type: x proximity;
	}

	.board-column {
		display: grid;
		width: min(310px, 82vw);
		min-width: 270px;
		max-height: min(72vh, 900px);
		grid-template-rows: auto minmax(0, 1fr);
		border: 1px solid var(--line);
		border-radius: var(--r-lg);
		background: color-mix(in srgb, var(--sunken) 40%, transparent);
		scroll-snap-align: start;
	}

	.column-heading {
		align-items: center;
		justify-content: space-between;
		gap: 9px;
		padding: 13px;
		border-bottom: 1px solid var(--line);
		background: color-mix(in srgb, var(--surface) 72%, transparent);
		border-radius: var(--r-lg) var(--r-lg) 0 0;
	}

	.column-heading h2 {
		font: 700 var(--fs-sm) / 1.2 var(--font-display);
	}

	.column-heading .hint {
		display: block;
		margin-top: 4px;
		font-size: 0.62rem;
	}

	.column-totals {
		align-items: center;
		gap: 7px;
	}

	.column-tasks {
		min-height: 90px;
		align-content: start;
		flex-direction: column;
		gap: 9px;
		overflow-y: auto;
		padding: 10px;
	}

	.task-card {
		align-items: stretch;
		flex-direction: column;
		gap: calc(var(--row-pad) * 0.65);
		padding: calc(var(--row-pad) + 2px);
		border-radius: var(--r);
		box-shadow: 0 2px 9px color-mix(in srgb, var(--ink) 5%, transparent);
	}

	.blocked-card {
		border-left: 3px solid var(--danger);
	}

	.task-card-top,
	.task-context,
	.task-card-footer {
		align-items: center;
		justify-content: space-between;
		gap: 7px;
	}

	.task-title {
		padding: 0;
		border: 0;
		background: transparent;
		color: var(--ink);
		font: 700 var(--fs-sm) / 1.3 var(--font-display);
		text-align: left;
		overflow-wrap: anywhere;
	}

	.task-title:hover {
		color: var(--accent);
	}

	.task-excerpt {
		display: -webkit-box;
		overflow: hidden;
		color: var(--ink-2);
		font-size: var(--fs-xs);
		line-clamp: 2;
		-webkit-box-orient: vertical;
		-webkit-line-clamp: 2;
	}

	.task-context,
	.task-card-footer {
		flex-wrap: wrap;
	}

	.task-context :global(.flag) {
		max-width: 190px;
		overflow: hidden;
		text-overflow: ellipsis;
	}

	.task-card-footer {
		border-top: 1px solid var(--line);
		padding-top: calc(var(--row-pad) * 0.55);
	}

	.assignee {
		overflow: hidden;
		color: var(--ink-2);
		font-size: var(--fs-xs);
		text-overflow: ellipsis;
		white-space: nowrap;
	}

	.task-counts {
		display: inline-flex;
		gap: 8px;
		color: var(--ink-3);
		font: 500 0.67rem / 1.2 var(--font-mono);
		white-space: nowrap;
	}

	.quick-status .select {
		min-height: 32px;
		padding: 5px 8px;
		font-size: var(--fs-xs);
	}

	.column-empty {
		padding: 14px 8px;
		color: var(--ink-3);
		font-size: var(--fs-xs);
		text-align: center;
	}

	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0, 0, 0, 0);
		white-space: nowrap;
	}

	.section-panel {
		display: grid;
		gap: 22px;
	}

	.section-head h2 {
		margin-top: 5px;
		font: 700 var(--fs-lg) / 1.2 var(--font-display);
	}

	.section-actions,
	.roster-actions,
	.form-actions {
		align-items: center;
		gap: 8px;
	}

	.roster-list,
	.gate-list,
	.sprint-list {
		display: grid;
	}

	.roster-row {
		align-items: center;
		justify-content: space-between;
		gap: 15px;
		padding: 13px 0;
		border-bottom: 1px solid var(--line);
	}

	.owner-row {
		border-top: 1px solid var(--line);
	}

	.person {
		flex-direction: column;
		gap: 2px;
	}

	.roster-empty {
		padding: 12px 0;
	}

	.member-form {
		display: grid;
		gap: 15px;
		padding-top: 20px;
		border-top: 1px solid var(--line);
	}

	.member-form h3,
	.sprint-heading h3 {
		font: 700 var(--fs-md) / 1.2 var(--font-display);
	}

	.member-form-fields {
		align-items: end;
		gap: 12px;
	}

	.member-form-fields .field {
		flex: 1;
	}

	.gate-list {
		border-top: 1px solid var(--line);
	}

	.gate-card {
		padding: 16px 0;
		border-bottom: 1px solid var(--line);
	}

	.gate-main {
		display: grid;
		gap: 9px;
	}

	.gate-title {
		align-items: baseline;
		gap: 10px;
	}

	.gate-order {
		color: var(--accent);
		font: 600 0.68rem / 1 var(--font-mono);
		white-space: nowrap;
	}

	.gate-title h3 {
		font: 700 var(--fs-md) / 1.2 var(--font-display);
	}

	.gate-meta {
		align-items: center;
		flex-wrap: wrap;
		gap: 8px 12px;
	}

	.gate-criteria {
		max-width: 72ch;
		color: var(--ink-2);
		font-size: var(--fs-sm);
	}

	.api-gap-note {
		padding: 10px 12px;
		border-left: 2px solid var(--signal);
		background: var(--signal-soft);
		color: var(--ink-2);
		font-size: var(--fs-xs);
	}

	.sprint-section {
		display: grid;
		gap: 13px;
		margin-top: 10px;
		padding-top: 22px;
		border-top: 1px solid var(--line);
	}

	.sprint-heading {
		align-items: center;
		justify-content: space-between;
	}

	.sprint-heading h3 {
		margin-top: 4px;
	}

	.sprint-list {
		gap: 9px;
	}

	.sprint-card {
		padding: 14px;
		border: 1px solid var(--line);
		border-radius: var(--r);
		background: color-mix(in srgb, var(--surface) 72%, transparent);
	}

	.sprint-dates {
		display: flex;
		align-items: center;
		gap: 10px;
	}

	.sprint-card h4 {
		font: 650 var(--fs-sm) / 1.2 var(--font-display);
	}

	.sprint-card p {
		margin-top: 4px;
		font-size: var(--fs-xs);
	}

	.form-stack {
		display: grid;
		gap: 15px;
	}

	.form-actions {
		justify-content: end;
		margin-top: 5px;
	}

	.form-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 12px;
	}

	.check-row {
		display: flex;
		align-items: center;
		gap: 9px;
		font-size: var(--fs-sm);
	}

	.date-fields {
		gap: 12px;
	}

	.date-fields .field {
		flex: 1;
	}

	.not-found {
		display: grid;
		max-width: 680px;
		justify-items: start;
		gap: 16px;
	}

	@media (max-width: 720px) {
		.project-head {
			align-items: start;
			flex-direction: column;
		}

		.project-meta {
			align-items: start;
		}

		.overview-grid {
			grid-template-columns: 1fr;
		}

		.member-form-fields {
			align-items: stretch;
			flex-direction: column;
		}

		.board-toolbar {
			align-items: stretch;
			flex-direction: column;
		}

		.board-filters {
			align-items: stretch;
			flex-wrap: wrap;
		}

		.board-filters .field {
			min-width: min(100%, 190px);
			flex: 1;
		}
	}

	@media (max-width: 520px) {
		.section-head,
		.gate-card,
		.sprint-card {
			align-items: stretch;
			flex-direction: column;
		}

		.section-head {
			align-items: start;
		}

		.section-actions {
			flex-wrap: wrap;
		}

		.date-fields {
			flex-direction: column;
		}

		.form-grid {
			grid-template-columns: 1fr;
		}

		.sprint-dates {
			align-items: start;
			flex-direction: column;
		}
	}
</style>
