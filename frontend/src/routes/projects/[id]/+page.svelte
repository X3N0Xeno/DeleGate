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
		removeProjectMember
	} from '#lib/api/projects';
	import { passGate } from '#lib/api/tasks';
	import { messageFromError } from '#lib/api/form-errors';
	import type {
		Gate,
		GatePassResponse,
		ProjectBoard,
		ProjectMember,
		ProjectMembersResponse,
		ProjectRole,
		ProjectSummary,
		Sprint
	} from '#lib/api/types';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import FieldErrors from '#lib/components/FieldErrors.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import ProgressBar from '#lib/components/ProgressBar.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import { refreshProjects, setActiveProject } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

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
	let createdSprints = $state<Sprint[]>([]);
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
		} catch (reason) {
			error = messageFromError(reason, 'This project could not be loaded.');
		} finally {
			loading = false;
		}
	});

	async function selectTab(tab: ProjectTab): Promise<void> {
		activeTab = tab;
		if (tab === 'members' && !members && !membersLoading) await loadMembers();
		if (tab === 'gates' && !gatesLoaded && !gatesLoading) await loadGates();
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
			const board: ProjectBoard = await getProjectBoard(projectId);
			gates = board.gates;
			gatesLoaded = true;
		} catch (reason) {
			gatesError = messageFromError(reason, 'Project gates could not be loaded.');
		} finally {
			gatesLoading = false;
		}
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
			const sprint = await addProjectSprint(projectId, {
				name: sprintName,
				goal: sprintGoal,
				start_date: sprintStart || null,
				end_date: sprintEnd || null
			});
			createdSprints = [sprint, ...createdSprints];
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

{#if loading}
	<LoadingSkeleton rows={3} />
{:else if error || !project}
	<div class="not-found">
		<ErrorBanner message={error || 'This project could not be loaded.'} />
		<a class="button button-quiet" href="/projects">Back to Projects</a>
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

	<section class="project-progress panel">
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
				<section class="panel overview-card">
					<p class="eyebrow">In this project</p>
					<div class="stats-row">
						<div><strong>{project.task_count}</strong><span>Tasks</span></div>
						<div><strong>{project.completed_count}</strong><span>Completed</span></div>
						<div><strong>{project.progress_percent}%</strong><span>Progress</span></div>
					</div>
					<p class="muted">{project.grove?.name ?? 'No Grove associated'}</p>
				</section>
				<section class="panel overview-card">
					<p class="eyebrow">Project access</p>
					<StatusBadge label={project.role.replace('_', ' ')} tone={roleTone(project.role)} />
					<p class="muted">
						{canManage
							? 'You can manage this project, its roster, gates, and sprints.'
							: 'You can view this project and its accessible work.'}
					</p>
					<button class="button button-quiet" type="button" onclick={() => void selectTab('members')}>
						View members
					</button>
				</section>
			</div>
		{:else if activeTab === 'board'}
			<EmptyState
				title="The board arrives in Phase 4"
				description="The project is connected to the live API. Kanban columns and task interactions are not part of this phase."
			>
				<a class="button button-quiet" href="/pool">Open Task Pool</a>
			</EmptyState>
		{:else if activeTab === 'members'}
			<div class="panel section-panel">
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
											class="button button-quiet"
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
							<button class="button" type="submit" disabled={addMemberBusy}>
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
			<div class="panel section-panel">
				<header class="section-head">
					<div>
						<p class="eyebrow">Delivery stages</p>
						<h2>Gates & Sprints</h2>
					</div>
					{#if canManage}
						<div class="section-actions">
							<button class="button button-quiet" type="button" onclick={() => (createGateOpen = true)}>Create Gate</button>
							<button class="button" type="button" onclick={() => (createSprintOpen = true)}>Create Sprint</button>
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
									</div>
									{#if canManage && gate.is_unlocked && !gate.is_passed}
										<button
											class="button button-quiet"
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
						{#if createdSprints.length}
							<div class="sprint-list">
								{#each createdSprints as sprint (sprint.id)}
									<article class="sprint-card">
										<div>
											<h4>{sprint.name}</h4>
											<p class="muted">{sprint.goal || 'No sprint goal provided.'}</p>
										</div>
										<span class="hint">{sprint.start_date ?? 'No start'} – {sprint.end_date ?? 'No end'}</span>
									</article>
								{/each}
							</div>
						{:else}
							<EmptyState
								title="Sprint list unavailable"
								description="The API has sprint creation but no sprint-list endpoint. Sprints created during this visit will appear here."
							/>
						{/if}
					</div>
				{/if}
			</div>
		{/if}
	</div>
{/if}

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
				<button class="button button-quiet" type="button" onclick={() => (createGateOpen = false)}>Cancel</button>
				<button class="button" type="submit" disabled={gateFormBusy}>{gateFormBusy ? 'Creating…' : 'Create Gate'}</button>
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
				<button class="button button-quiet" type="button" onclick={() => (createSprintOpen = false)}>Cancel</button>
				<button class="button" type="submit" disabled={sprintFormBusy}>{sprintFormBusy ? 'Creating…' : 'Create Sprint'}</button>
			</div>
		</form>
	</Modal>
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
	}
</style>
