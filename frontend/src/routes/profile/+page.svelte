<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { getProfile, updateProfile } from '#lib/api/profile';
	import { getPool } from '#lib/api/tasks';
	import { refreshWorkspace, projectsState } from '#lib/stores/projects.svelte';
	import { authState } from '#lib/stores/auth.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import type { ProfileResponse } from '#lib/api/types';

	let profile = $state<ProfileResponse | null>(null);
	let loading = $state(true);
	let saving = $state(false);
	let error = $state('');
	let form = $state({
		first_name: '',
		last_name: '',
		role_title: '',
		department: '',
		bio: ''
	});
	let mined = $state(0);
	let completed = $derived(projectsState.items.reduce((sum, project) => sum + project.completed_count, 0));
	let dispatched = $derived(projectsState.items.reduce((sum, project) => sum + project.task_count, 0));
	let completionRate = $derived(dispatched ? Math.round((completed / dispatched) * 100) : 0);
	let canSwitchWorkspace = $derived(
		projectsState.groves.some((grove) => grove.role === 'ADMIN') ||
			projectsState.items.some((project) => ['GROVE_ADMIN', 'OWNER', 'MANAGER'].includes(project.role))
	);

	onMount(async () => {
		try {
			await refreshWorkspace().catch(() => undefined);
			profile = await getProfile();
			form = {
				first_name: profile.user.first_name,
				last_name: profile.user.last_name,
				role_title: profile.role_title,
				department: profile.department,
				bio: profile.bio
			};
			const pool = await getPool();
			mined = pool.filter((task) => task.claimed_by?.id === authState.me?.user.id).length;
		} catch (reason) {
			error = reason instanceof Error ? reason.message : 'Could not load your profile.';
		} finally {
			loading = false;
		}
	});

	async function save(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		saving = true;
		try {
			profile = await updateProfile(form);
			notify('Profile saved.', 'success');
		} catch (reason) {
			notify(reason instanceof Error ? reason.message : 'Profile could not be saved.', 'error');
		} finally {
			saving = false;
		}
	}
</script>

<svelte:head><title>Profile · DeleGate</title></svelte:head>

<div class="profile-page">
	{#if loading}
		<p class="muted">Loading profile…</p>
	{:else if error}
		<div class="error-banner" role="alert">{error}</div>
	{:else if profile}
		<header class="profile-head">
			<div class="profile-id">
				<span class="monogram">{profile.user.username.slice(0, 2).toUpperCase()}</span>
				<div><h1>{profile.user.full_name || profile.user.username}</h1><p>{profile.role_title || profile.department ? `${profile.role_title}${profile.role_title && profile.department ? ', ' : ''}${profile.department}` : `@${profile.user.username}`}</p></div>
			</div>
			<div class="profile-actions">
				<span class="role-pill flag flag-accent">{canSwitchWorkspace ? 'Manager / Admin' : 'Member'}</span>
			</div>
		</header>

		<dl class="profile-stats">
			<div><dt>{dispatched}</dt><dd>Tasks dispatched</dd></div>
			<div><dt>{mined}</dt><dd>Tasks mined</dd></div>
			<div><dt>{completed}</dt><dd>Completed</dd></div>
			<div><dt>{completionRate}<small>%</small></dt><dd>Completion rate</dd></div>
		</dl>

		<form class="profile-form" onsubmit={save}>
			<section class="profile-row">
				<div class="setting-copy"><h2>Groves &amp; Projects</h2><p>Your workspace access is governed by your assigned Grove and Project roles.</p></div>
				<div class="setting-controls identity-grid">
					<div class="field full">
						<span class="label">Groves</span>
						<div class="assignment-pills">
							{#each projectsState.groves as grove (grove.id)}
								<span class="gate-pill">{grove.name} · {grove.role === 'ADMIN' ? 'Grove Admin' : 'Grove Member'}</span>
							{:else}
								<span class="hint">Not assigned to a Grove yet.</span>
							{/each}
						</div>
					</div>
					<div class="field full">
						<span class="label">Project Assignments</span>
						<div class="assignment-pills">
							{#each projectsState.items as project (project.id)}
								<span class="gate-pill">{project.name} · {project.role.replace('_', ' ')}</span>
							{:else}
								<span class="hint">No explicit project assignments (Grove Admins inherit access to all Grove projects).</span>
							{/each}
						</div>
					</div>
				</div>
			</section>

			<section class="profile-row">
				<div class="setting-copy"><h2>Workspace</h2><p>The workspace DeleGate opens when you sign in. You can still switch from the account menu at any time.</p></div>
				<div class="setting-controls">
					<span class="label">Open to</span>
					<div class="segmented">
						<button type="button" class={profile.preferred_role !== 'ASSIGNER' ? 'active' : ''} onclick={() => void goto('/')}>Open work</button>
						<button type="button" class={profile.preferred_role === 'ASSIGNER' ? 'active' : ''} onclick={() => void goto('/projects')}>Gate hub</button>
					</div>
				</div>
			</section>

			<section class="profile-row">
				<div class="setting-copy"><h2>Identity</h2><p>How your name appears on tasks and comments.</p></div>
				<div class="setting-controls identity-grid">
					<div class="field"><label for="first-name">First name</label><input id="first-name" class="input" bind:value={form.first_name} /></div>
					<div class="field"><label for="last-name">Last name</label><input id="last-name" class="input" bind:value={form.last_name} /></div>
					<div class="field full"><label for="username">Username</label><input id="username" class="input" value={profile.user.username} disabled /><small>Username can't be changed.</small></div>
					<div class="field"><label for="role-title">Role title</label><input id="role-title" class="input" bind:value={form.role_title} /></div>
					<div class="field"><label for="department">Department</label><input id="department" class="input" bind:value={form.department} /></div>
				</div>
			</section>

			<section class="profile-row">
				<div class="setting-copy"><h2>About</h2><p>A few lines for the people you work with.</p></div>
				<div class="setting-controls"><div class="field"><label for="bio">Bio</label><textarea id="bio" class="textarea" placeholder="What you work on and how to reach you." bind:value={form.bio}></textarea></div></div>
			</section>
			<div class="settings-save"><button class="btn" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save profile'}</button></div>
		</form>
	{/if}
</div>

<style>
	.assignment-pills {
		display: flex;
		flex-wrap: wrap;
		gap: 8px;
		margin-top: 6px;
	}
</style>
