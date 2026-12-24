<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import {
		addGroveMember,
		createGrove,
		createProject,
		getGroveMembers
	} from '#lib/api/projects';
	import { messageFromError } from '#lib/api/form-errors';
	import type { GroveMember, GroveMembersResponse, GroveRole, GroveSummary } from '#lib/api/types';
	import ConfirmDialog from '#lib/components/ConfirmDialog.svelte';
	import EmptyState from '#lib/components/EmptyState.svelte';
	import ErrorBanner from '#lib/components/ErrorBanner.svelte';
	import FieldErrors from '#lib/components/FieldErrors.svelte';
	import LoadingSkeleton from '#lib/components/LoadingSkeleton.svelte';
	import Modal from '#lib/components/Modal.svelte';
	import ProgressBar from '#lib/components/ProgressBar.svelte';
	import StatusBadge from '#lib/components/StatusBadge.svelte';
	import { refreshWorkspace, projectsState } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

	let loading = $state(true);
	let pageError = $state('');
	let createGroveOpen = $state(false);
	let createProjectOpen = $state(false);
	let groveMembersTarget = $state<GroveSummary | null>(null);
	let groveMembers = $state<GroveMembersResponse | null>(null);
	let groveMembersLoading = $state(false);
	let groveMembersError = $state('');
	let groveMemberError = $state<unknown>(null);
	let createGroveError = $state<unknown>(null);
	let createProjectError = $state<unknown>(null);
	let createGroveBusy = $state(false);
	let createProjectBusy = $state(false);
	let addGroveMemberBusy = $state(false);
	let groveName = $state('');
	let groveDescription = $state('');
	let projectName = $state('');
	let projectDescription = $state('');
	let projectGroveId = $state('');
	let groveMemberUsername = $state('');
	let groveMemberRole = $state<GroveRole>('MEMBER');
	let selectedGroveId = $state<number | null>(null);
	let groveMemberToUpdate = $state<GroveMember | null>(null);

	let adminGroves = $derived(projectsState.groves.filter((grove) => grove.role === 'ADMIN'));
	let canCreateProject = $derived(projectsState.groves.length === 0 || adminGroves.length > 0);
	let visibleGroves = $derived(
		selectedGroveId === null
			? projectsState.groves
			: projectsState.groves.filter((grove) => grove.id === selectedGroveId)
	);
	let ungroupedProjects = $derived(
		selectedGroveId === null
			? projectsState.items.filter((project) => project.grove === null)
			: []
	);

	onMount(async () => {
		try {
			await refreshWorkspace();
			const create = page.url.searchParams.get('create');
			if (create === 'grove') createGroveOpen = true;
			if (create === 'project' && canCreateProject) openProjectForm();
		} catch (error) {
			pageError = messageFromError(error, 'The workspace could not be loaded.');
		} finally {
			loading = false;
		}
	});

	function projectsForGrove(groveId: number) {
		return projectsState.items.filter((project) => project.grove?.id === groveId);
	}

	function chooseGrove(event: Event): void {
		const value = (event.currentTarget as HTMLSelectElement).value;
		selectedGroveId = value === 'all' ? null : Number(value);
	}

	function openProjectForm(): void {
		projectGroveId = String(adminGroves[0]?.id ?? '');
		createProjectError = null;
		createProjectOpen = true;
	}

	async function submitGrove(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		createGroveBusy = true;
		createGroveError = null;
		try {
			await createGrove({ name: groveName, description: groveDescription });
			await refreshWorkspace();
			groveName = '';
			groveDescription = '';
			createGroveOpen = false;
			notify('Grove created.', 'success');
		} catch (error) {
			createGroveError = error;
		} finally {
			createGroveBusy = false;
		}
	}

	async function submitProject(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		createProjectBusy = true;
		createProjectError = null;
		try {
			const groveId = projectGroveId ? Number(projectGroveId) : undefined;
			await createProject({
				name: projectName,
				description: projectDescription,
				...(groveId === undefined ? {} : { grove_id: groveId })
			});
			await refreshWorkspace();
			projectName = '';
			projectDescription = '';
			createProjectOpen = false;
			notify('Project created.', 'success');
		} catch (error) {
			createProjectError = error;
		} finally {
			createProjectBusy = false;
		}
	}

	async function openGroveMembers(grove: GroveSummary): Promise<void> {
		groveMembersTarget = grove;
		groveMembers = null;
		groveMembersError = '';
		groveMembersLoading = true;
		try {
			groveMembers = await getGroveMembers(grove.id);
		} catch (error) {
			groveMembersError = messageFromError(error, 'Grove members could not be loaded.');
		} finally {
			groveMembersLoading = false;
		}
	}

	async function submitGroveMember(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		if (!groveMembersTarget) return;
		addGroveMemberBusy = true;
		groveMemberError = null;
		try {
			await addGroveMember(groveMembersTarget.id, {
				username: groveMemberUsername,
				role: groveMemberRole
			});
			groveMemberUsername = '';
			groveMembers = await getGroveMembers(groveMembersTarget.id);
			await refreshWorkspace();
			notify('Grove membership saved.', 'success');
		} catch (error) {
			groveMemberError = error;
		} finally {
			addGroveMemberBusy = false;
		}
	}

	async function updateGroveMemberRole(): Promise<void> {
		if (!groveMembersTarget || !groveMemberToUpdate) return;
		addGroveMemberBusy = true;
		groveMemberError = null;
		try {
			await addGroveMember(groveMembersTarget.id, {
				user_id: groveMemberToUpdate.user.id,
				role: groveMemberRole
			});
			groveMemberToUpdate = null;
			groveMembers = await getGroveMembers(groveMembersTarget.id);
			await refreshWorkspace();
			notify('Grove role updated.', 'success');
		} catch (error) {
			groveMemberError = error;
		} finally {
			addGroveMemberBusy = false;
		}
	}
</script>

<svelte:head>
	<title>Projects & Groves · DeleGate</title>
</svelte:head>

<div class="page">
<header class="page-head">
	<div>
		<p class="eyebrow">Shared workspaces</p>
		<h1 class="page-title">Projects & Groves</h1>
		<p class="page-sub">Browse the work you can access, organize projects, and manage the people in your Groves.</p>
	</div>
	<div class="head-actions">
		<button class="btn btn-quiet" type="button" onclick={() => (createGroveOpen = true)}>
			New Grove
		</button>
		<button
			class="btn"
			type="button"
			disabled={!canCreateProject}
			title={canCreateProject ? undefined : 'You need Grove Admin access to create a project.'}
			onclick={openProjectForm}
		>
			New Project
		</button>
	</div>
</header>

{#if loading}
	<LoadingSkeleton rows={4} />
{:else if pageError}
	<ErrorBanner message={pageError} retry={() => void refreshWorkspace().catch((error) => (pageError = messageFromError(error, 'The workspace could not be loaded.')))} />
{:else}
	<section class="directory-controls sheet-section">
		<div>
			<p class="eyebrow">Your directory</p>
			<p class="directory-count">
				<strong>{projectsState.groves.length}</strong> Groves
				<span aria-hidden="true">·</span>
				<strong>{projectsState.items.length}</strong> accessible Projects
			</p>
		</div>
		<label class="field grove-filter">
			<span>Show Grove</span>
			<select class="select" value={selectedGroveId ?? 'all'} onchange={chooseGrove}>
				<option value="all">All Groves</option>
				{#each projectsState.groves as grove (grove.id)}
					<option value={grove.id}>{grove.name}</option>
				{/each}
			</select>
		</label>
	</section>

	{#if visibleGroves.length === 0 && ungroupedProjects.length === 0}
		<EmptyState
			title="A workspace starts with a Grove"
			description="Create a Grove to gather people and projects around shared work."
		>
			<button class="btn" type="button" onclick={() => (createGroveOpen = true)}>Create a Grove</button>
		</EmptyState>
	{/if}

	<div class="grove-list">
		{#each visibleGroves as grove (grove.id)}
			<section class="grove-section sheet-section">
				<header class="grove-head">
					<div>
						<p class="eyebrow">{grove.role === 'ADMIN' ? 'Grove Admin' : 'Grove Member'}</p>
						<h2>{grove.name}</h2>
						{#if grove.description}<p class="muted">{grove.description}</p>{/if}
					</div>
					<div class="grove-actions">
						<StatusBadge label={grove.role} tone={grove.role === 'ADMIN' ? 'accent' : 'neutral'} />
						{#if grove.role === 'ADMIN'}
							<button class="btn btn-quiet" type="button" onclick={() => void openGroveMembers(grove)}>
								Members
							</button>
						{/if}
					</div>
				</header>
				<div class="project-grid">
					{#each projectsForGrove(grove.id) as project (project.id)}
						<a class="project-card sheet-section" href={`/projects/${project.id}`}>
							<div class="card-top">
								<p class="eyebrow">Project</p>
								<StatusBadge label={project.role.replace('_', ' ')} tone={project.role === 'GROVE_ADMIN' || project.role === 'MANAGER' || project.role === 'OWNER' ? 'accent' : 'neutral'} />
							</div>
							<h3>{project.name}</h3>
							<p class="muted description">{project.description || 'No description provided.'}</p>
							<ProgressBar value={project.progress_percent} label={`${project.name} progress`} />
							<p class="hint">{project.completed_count} of {project.task_count} tasks complete</p>
						</a>
					{:else}
						<p class="hint no-projects">No projects in this Grove yet.</p>
					{/each}
				</div>
			</section>
		{/each}

		{#if ungroupedProjects.length}
			<section class="grove-section sheet-section">
				<header class="grove-head">
					<div>
						<p class="eyebrow">Direct access</p>
						<h2>Other Projects</h2>
						<p class="muted">Projects you can access without Grove membership.</p>
					</div>
				</header>
				<div class="project-grid">
					{#each ungroupedProjects as project (project.id)}
						<a class="project-card sheet-section" href={`/projects/${project.id}`}>
							<div class="card-top">
								<p class="eyebrow">Project</p>
								<StatusBadge label={project.role.replace('_', ' ')} tone={project.role === 'GROVE_ADMIN' || project.role === 'MANAGER' || project.role === 'OWNER' ? 'accent' : 'neutral'} />
							</div>
							<h3>{project.name}</h3>
							<p class="muted description">{project.description || 'No description provided.'}</p>
							<ProgressBar value={project.progress_percent} label={`${project.name} progress`} />
							<p class="hint">{project.completed_count} of {project.task_count} tasks complete</p>
						</a>
					{/each}
				</div>
			</section>
		{/if}
	</div>
{/if}
</div>

{#if createGroveOpen}
	<Modal
		title="Create a Grove"
		description="A Grove is a shared space for people and projects."
		onClose={() => (createGroveOpen = false)}
	>
		<form class="form-stack" onsubmit={submitGrove}>
			{#if createGroveError}
				<ErrorBanner message={messageFromError(createGroveError, 'Grove could not be created.')} />
			{/if}
			<div class="field">
				<label for="grove-name">Name</label>
				<input id="grove-name" class="input" bind:value={groveName} required maxlength="150" data-initial-focus />
				<FieldErrors error={createGroveError} field="name" />
			</div>
			<div class="field">
				<label for="grove-description">Description <span class="hint">Optional</span></label>
				<textarea id="grove-description" class="textarea" bind:value={groveDescription}></textarea>
				<FieldErrors error={createGroveError} field="description" />
			</div>
			<div class="form-actions">
				<button class="btn btn-quiet" type="button" onclick={() => (createGroveOpen = false)}>Cancel</button>
				<button class="btn" type="submit" disabled={createGroveBusy}>{createGroveBusy ? 'Creating…' : 'Create Grove'}</button>
			</div>
		</form>
	</Modal>
{/if}

{#if createProjectOpen}
	<Modal
		title="Create a Project"
		description="Choose an administered Grove for the project."
		onClose={() => (createProjectOpen = false)}
	>
		<form class="form-stack" onsubmit={submitProject}>
			{#if createProjectError}
				<ErrorBanner message={messageFromError(createProjectError, 'Project could not be created.')} />
			{/if}
			<div class="field">
				<label for="project-name">Name</label>
				<input id="project-name" class="input" bind:value={projectName} required maxlength="150" data-initial-focus />
				<FieldErrors error={createProjectError} field="name" />
			</div>
			<div class="field">
				<label for="project-description">Description <span class="hint">Optional</span></label>
				<textarea id="project-description" class="textarea" bind:value={projectDescription}></textarea>
				<FieldErrors error={createProjectError} field="description" />
			</div>
			{#if adminGroves.length}
				<div class="field">
					<label for="project-grove">Grove</label>
					<select id="project-grove" class="select" bind:value={projectGroveId} required>
						{#each adminGroves as grove (grove.id)}
							<option value={grove.id}>{grove.name}</option>
						{/each}
					</select>
					<FieldErrors error={createProjectError} field="grove_id" />
				</div>
			{:else}
				<p class="hint">No Grove exists yet, so the API will create your default workspace Grove.</p>
			{/if}
			<div class="form-actions">
				<button class="btn btn-quiet" type="button" onclick={() => (createProjectOpen = false)}>Cancel</button>
				<button class="btn" type="submit" disabled={createProjectBusy}>{createProjectBusy ? 'Creating…' : 'Create Project'}</button>
			</div>
		</form>
	</Modal>
{/if}

{#if groveMembersTarget}
	<Modal
		title={`${groveMembersTarget.name} members`}
		description="Add a user or change an existing Grove role."
		mode="drawer"
		onClose={() => {
			groveMembersTarget = null;
			groveMembers = null;
		}}
	>
		<div class="member-panel">
			{#if groveMembersError}
				<ErrorBanner message={groveMembersError} />
			{/if}
			{#if groveMembersLoading}
				<LoadingSkeleton rows={3} />
			{:else if groveMembers}
				<ul class="member-list">
					{#each groveMembers.members as member (member.user.id)}
						<li>
							<div>
								<strong>{member.user.full_name}</strong>
								<span class="hint">@{member.user.username}</span>
							</div>
							<div class="member-actions">
								<StatusBadge label={member.role} tone={member.role === 'ADMIN' ? 'accent' : 'neutral'} />
								<button
									class="btn btn-quiet"
									type="button"
									aria-label={`Change ${member.user.username} role`}
									onclick={() => {
										groveMemberToUpdate = member;
										groveMemberRole = member.role;
									}}
								>
									Edit
								</button>
							</div>
						</li>
					{/each}
				</ul>
			{/if}

			<form class="form-stack member-form" onsubmit={submitGroveMember}>
				<h3>Add or update a member</h3>
				{#if groveMemberError}
					<ErrorBanner message={messageFromError(groveMemberError, 'Membership could not be saved.')} />
				{/if}
				<div class="field">
					<label for="grove-member-username">Username</label>
					<input id="grove-member-username" class="input" bind:value={groveMemberUsername} required autocomplete="off" />
					<FieldErrors error={groveMemberError} field="user" />
				</div>
				<div class="field">
					<label for="grove-member-role">Role</label>
					<select id="grove-member-role" class="select" bind:value={groveMemberRole}>
						<option value="MEMBER">Member</option>
						<option value="ADMIN">Admin</option>
					</select>
					<FieldErrors error={groveMemberError} field="role" />
				</div>
				<button class="btn" type="submit" disabled={addGroveMemberBusy}>
					{addGroveMemberBusy ? 'Saving…' : 'Save membership'}
				</button>
			</form>
		</div>
	</Modal>
{/if}

{#if groveMemberToUpdate && groveMembersTarget}
	<ConfirmDialog
		title={`Update ${groveMemberToUpdate.user.username}`}
		description="Choose the Grove role to apply to this member."
		confirmLabel="Save role"
		onClose={() => (groveMemberToUpdate = null)}
		onConfirm={updateGroveMemberRole}
	>
		<div class="field">
			<label for="edit-grove-member-role">Role</label>
			<select id="edit-grove-member-role" class="select" bind:value={groveMemberRole}>
				<option value="MEMBER">Member</option>
				<option value="ADMIN">Admin</option>
			</select>
		</div>
		{#if groveMemberError}
			<ErrorBanner message={messageFromError(groveMemberError, 'Role could not be updated.')} />
		{/if}
	</ConfirmDialog>
{/if}

<style>
	.head-actions,
	.grove-actions,
	.member-actions,
	.form-actions {
		display: flex;
		align-items: center;
		gap: 9px;
	}

	.directory-controls {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 20px;
		margin-bottom: 20px;
	}

	.directory-count {
		display: flex;
		align-items: baseline;
		gap: 8px;
		margin-top: 6px;
		color: var(--ink-2);
		font-size: var(--fs-sm);
	}

	.directory-count strong {
		color: var(--ink);
		font: 700 var(--fs-md) / 1 var(--font-display);
	}

	.grove-filter {
		width: min(250px, 42%);
	}

	.grove-list {
		display: grid;
		gap: 18px;
	}

	.grove-section {
		display: grid;
		gap: 20px;
	}

	.grove-head {
		display: flex;
		align-items: start;
		justify-content: space-between;
		gap: 16px;
	}

	.grove-head h2 {
		margin-top: 5px;
		font: 700 var(--fs-lg) / 1.2 var(--font-display);
	}

	.grove-head .muted {
		margin-top: 5px;
		font-size: var(--fs-sm);
	}

	.project-grid {
		display: grid;
		grid-template-columns: repeat(auto-fill, minmax(min(100%, 260px), 1fr));
		gap: 12px;
	}

	.project-card {
		display: grid;
		align-content: start;
		gap: 11px;
		color: var(--ink);
		transition: border-color var(--dur-fast), transform var(--dur-fast);
	}

	.project-card:hover {
		border-color: color-mix(in srgb, var(--accent) 50%, var(--line));
		text-decoration: none;
		transform: translateY(-2px);
	}

	.card-top {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 8px;
	}

	.project-card h3 {
		font: 700 var(--fs-md) / 1.25 var(--font-display);
	}

	.description {
		min-height: 2.8em;
		font-size: var(--fs-sm);
	}

	.no-projects {
		padding: 6px 0;
	}

	.form-stack {
		display: grid;
		gap: 16px;
	}

	.form-actions {
		justify-content: end;
		margin-top: 5px;
	}

	.member-panel {
		display: grid;
		gap: 22px;
	}

	.member-list {
		display: grid;
		margin: 0;
		padding: 0;
		list-style: none;
	}

	.member-list li {
		display: flex;
		align-items: center;
		justify-content: space-between;
		gap: 12px;
		padding: 12px 0;
		border-bottom: 1px solid var(--line);
	}

	.member-list li > div:first-child {
		display: grid;
		gap: 3px;
	}

	.member-form {
		padding-top: 18px;
		border-top: 1px solid var(--line);
	}

	.member-form h3 {
		font: 700 var(--fs-md) / 1.25 var(--font-display);
	}

	@media (max-width: 720px) {
		.directory-controls,
		.grove-head {
			align-items: stretch;
			flex-direction: column;
		}

		.head-actions {
			flex-wrap: wrap;
		}

		.grove-filter {
			width: 100%;
		}
	}
</style>
