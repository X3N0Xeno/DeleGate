<script lang="ts">
	import { onMount } from 'svelte';
	import { getProfile, updateProfile } from '#lib/api/profile';
	import { fieldMessages, messageFromError } from '#lib/api/form-errors';
	import { notify } from '#lib/stores/toasts.svelte';
	import type { ProfileResponse } from '#lib/api/types';
	import StatusBadge from '#lib/components/StatusBadge.svelte';

	interface ProfileForm {
		first_name: string;
		last_name: string;
		role_title: string;
		department: string;
		bio: string;
	}

	const emptyForm: ProfileForm = {
		first_name: '',
		last_name: '',
		role_title: '',
		department: '',
		bio: ''
	};

	let form = $state<ProfileForm>({ ...emptyForm });
	let profile = $state<ProfileResponse | null>(null);
	let loading = $state(true);
	let saving = $state(false);
	let loadError = $state('');
	let errors = $state<Record<string, string[]>>({});

	onMount(async () => {
		try {
			profile = await getProfile();
			form = {
				first_name: profile.user.first_name,
				last_name: profile.user.last_name,
				role_title: profile.role_title,
				department: profile.department,
				bio: profile.bio
			};
		} catch (error) {
			loadError = messageFromError(error, 'Could not load your profile.');
		} finally {
			loading = false;
		}
	});

	function fieldError(name: string): string {
		return errors[name]?.[0] ?? '';
	}

	async function save(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		saving = true;
		errors = {};
		try {
			profile = await updateProfile(form);
			notify('Profile saved.', 'success');
		} catch (error) {
			errors = {
				first_name: fieldMessages(error, 'first_name'),
				last_name: fieldMessages(error, 'last_name'),
				role_title: fieldMessages(error, 'role_title'),
				department: fieldMessages(error, 'department'),
				bio: fieldMessages(error, 'bio')
			};
			notify(messageFromError(error, 'Profile could not be saved.'), 'error');
		} finally {
			saving = false;
		}
	}
</script>

<svelte:head>
	<title>Profile · DeleGate</title>
</svelte:head>

<div class="page page-narrow">
{#if profile}
<header class="page-head">
	<div class="profile-id">
		<span class="monogram" aria-hidden="true">{profile.user.username.slice(0, 2).toUpperCase()}</span>
		<div>
			<h1 class="page-title">{profile.user.full_name || profile.user.username}</h1>
			<p class="page-sub">
				{profile.role_title || profile.department
					? `${profile.role_title}${profile.role_title && profile.department ? ', ' : ''}${profile.department}`
					: `@${profile.user.username}`}
			</p>
		</div>
	</div>
	<StatusBadge label={profile.preferred_role.replace('_', ' ')} tone="accent" />
</header>
{/if}

{#if loading}
	<p class="muted" aria-live="polite">Loading profile…</p>
{:else if loadError}
	<div class="note note-danger" role="alert">{loadError}</div>
{:else if profile}
	<form class="ledger-form" onsubmit={save}>
		<section class="setting">
			<div>
				<h2 class="setting-title">Identity</h2>
				<p class="setting-desc">How your name appears on tasks and comments.</p>
			</div>
			<div class="setting-body">
				<div class="field-pair">
					<div class="field">
						<label for="first_name">First name</label>
						<input id="first_name" class="input" bind:value={form.first_name} />
						{#if fieldError('first_name')}<span class="field-error">{fieldError('first_name')}</span>{/if}
					</div>
					<div class="field">
						<label for="last_name">Last name</label>
						<input id="last_name" class="input" bind:value={form.last_name} />
						{#if fieldError('last_name')}<span class="field-error">{fieldError('last_name')}</span>{/if}
					</div>
				</div>
				<div class="field">
					<label for="username">Username</label>
					<input id="username" class="input" value={profile.user.username} disabled />
					<span class="hint">Usernames can't be changed.</span>
				</div>
				<div class="field">
					<label for="role_title">Role title</label>
					<input id="role_title" class="input" bind:value={form.role_title} />
					{#if fieldError('role_title')}<span class="field-error">{fieldError('role_title')}</span>{/if}
				</div>
				<div class="field">
					<label for="department">Department</label>
					<input id="department" class="input" bind:value={form.department} />
					{#if fieldError('department')}<span class="field-error">{fieldError('department')}</span>{/if}
				</div>
			</div>
		</section>

		<section class="setting">
			<div>
				<h2 class="setting-title">About</h2>
				<p class="setting-desc">A few lines for the people you work with.</p>
			</div>
			<div class="setting-body">
				<div class="field">
					<label for="bio">Bio</label>
					<textarea id="bio" class="textarea" bind:value={form.bio}></textarea>
					{#if fieldError('bio')}<span class="field-error">{fieldError('bio')}</span>{/if}
				</div>
			</div>
		</section>

		<div class="setting-foot">
			<button class="btn" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save profile'}</button>
		</div>
	</form>
{/if}
</div>
