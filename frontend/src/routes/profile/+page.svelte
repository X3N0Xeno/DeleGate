<script lang="ts">
	import { onMount } from 'svelte';
	import { getProfile, updateProfile } from '#lib/api/profile';
	import { fieldMessages, messageFromError } from '#lib/api/form-errors';
	import { notify } from '#lib/stores/toasts.svelte';
	import type { ProfileResponse } from '#lib/api/types';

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

<header class="page-head">
	<div>
		<p class="eyebrow">Your account</p>
		<h1 class="page-title">Profile</h1>
		<p class="page-sub">A little context for the people you work with.</p>
	</div>
</header>

{#if loading}
	<p class="muted" aria-live="polite">Loading profile…</p>
{:else if loadError}
	<div class="alert" role="alert">{loadError}</div>
{:else if profile}
	<form class="profile-form" onsubmit={save}>
		<div class="profile-id surface">
			<div class="profile-mark" aria-hidden="true">{profile.user.username.slice(0, 1).toUpperCase()}</div>
			<div>
				<strong>{profile.user.full_name}</strong>
				<p class="hint mono">@{profile.user.username} · {profile.preferred_role.toLowerCase()}</p>
			</div>
		</div>

		<section class="setting-section">
			<div>
				<h2>Identity</h2>
				<p>Your name and role in the team.</p>
			</div>
			<div class="setting-controls">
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

		<section class="setting-section">
			<div>
				<h2>About</h2>
				<p>Share a short note about your work.</p>
			</div>
			<div class="setting-controls">
				<div class="field">
					<label for="bio">Bio</label>
					<textarea id="bio" class="textarea" bind:value={form.bio}></textarea>
					{#if fieldError('bio')}<span class="field-error">{fieldError('bio')}</span>{/if}
				</div>
			</div>
		</section>

		<div class="form-actions">
			<button class="button" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save profile'}</button>
		</div>
	</form>
{/if}

<style>
	.profile-id {
		display: flex;
		align-items: center;
		gap: 15px;
		padding: 15px;
		border: 1px solid var(--line);
		border-radius: var(--r-lg);
	}

	.profile-id strong {
		font-family: var(--font-display);
	}

	.profile-mark {
		display: grid;
		width: 42px;
		height: 42px;
		place-items: center;
		border: 1px solid var(--line);
		border-radius: 50%;
		background: var(--accent-soft);
		color: var(--accent);
		font: 700 var(--fs-md) / 1 var(--font-display);
	}

	.field-pair {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 14px;
	}

	.form-actions {
		padding-top: 24px;
		border-top: 1px solid var(--line);
	}

	@media (max-width: 560px) {
		.field-pair {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
