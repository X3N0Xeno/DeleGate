<script lang="ts">
	import { onMount } from 'svelte';
	import { getSettings, priorities, updatePassword, updateSettings } from '#lib/api/settings';
	import type { PasswordUpdate } from '#lib/api/settings';
	import { fieldMessages, messageFromError } from '#lib/api/form-errors';
	import ThemeChoices from '#lib/components/ThemeChoices.svelte';
	import SunModePicker from '#lib/components/SunModePicker.svelte';
	import { setCompactView } from '#lib/stores/preferences.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import type { SettingsData } from '#lib/api/types';

	type SettingsForm = Pick<
		SettingsData,
		'default_priority' | 'compact_view' | 'email_notifications' | 'weekly_digest'
	>;

	let settings = $state<SettingsData | null>(null);
	let form = $state<SettingsForm>({
		default_priority: 'MED',
		compact_view: false,
		email_notifications: true,
		weekly_digest: false
	});
	let password = $state<PasswordUpdate>({
		current_password: '',
		new_password: '',
		confirm_password: ''
	});
	let loading = $state(true);
	let savingPreferences = $state(false);
	let savingPassword = $state(false);
	let errorMessage = $state('');
	let preferenceErrors = $state<Record<string, string[]>>({});
	let passwordErrors = $state<string[]>([]);

	onMount(async () => {
		try {
			settings = await getSettings();
			form = {
				default_priority: settings.default_priority,
				compact_view: settings.compact_view,
				email_notifications: settings.email_notifications,
				weekly_digest: settings.weekly_digest
			};
			setCompactView(settings.compact_view);
		} catch (error) {
			errorMessage = messageFromError(error, 'Could not load settings.');
		} finally {
			loading = false;
		}
	});

	function firstFieldError(errors: Record<string, string[]>, field: string): string {
		return errors[field]?.[0] ?? '';
	}

	function previewCompact(event: Event): void {
		form.compact_view = (event.currentTarget as HTMLInputElement).checked;
		setCompactView(form.compact_view);
	}

	async function savePreferences(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		savingPreferences = true;
		preferenceErrors = {};
		const previousCompact = settings?.compact_view ?? false;
		try {
			settings = await updateSettings(form);
			setCompactView(settings.compact_view);
			notify('Preferences saved.', 'success');
		} catch (error) {
			preferenceErrors = {
				default_priority: fieldMessages(error, 'default_priority'),
				compact_view: fieldMessages(error, 'compact_view'),
				email_notifications: fieldMessages(error, 'email_notifications'),
				weekly_digest: fieldMessages(error, 'weekly_digest')
			};
			form.compact_view = previousCompact;
			setCompactView(previousCompact);
			notify(messageFromError(error, 'Preferences could not be saved.'), 'error');
		} finally {
			savingPreferences = false;
		}
	}

	async function savePassword(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		savingPassword = true;
		passwordErrors = [];
		try {
			await updatePassword(password);
			password = { current_password: '', new_password: '', confirm_password: '' };
			notify('Password updated. Your session remains active.', 'success');
		} catch (error) {
			passwordErrors = fieldMessages(error, 'password');
			if (passwordErrors.length === 0) {
				passwordErrors = [
					...fieldMessages(error, 'current_password'),
					...fieldMessages(error, 'new_password'),
					...fieldMessages(error, 'confirm_password')
				];
			}
			if (passwordErrors.length === 0) {
				passwordErrors = [messageFromError(error, 'Password could not be updated.')];
			}
		} finally {
			savingPassword = false;
		}
	}
</script>

<svelte:head>
	<title>Settings · DeleGate</title>
</svelte:head>

<header class="page-head">
	<div>
		<p class="eyebrow">Your workspace</p>
		<h1 class="page-title">Settings</h1>
		<p class="page-sub">How DeleGate looks and behaves for you.</p>
	</div>
</header>

{#if loading}
	<p class="muted" aria-live="polite">Loading settings…</p>
{:else if errorMessage}
	<div class="alert" role="alert">{errorMessage}</div>
{:else if settings}
	<form class="settings-form" onsubmit={savePreferences}>
		<section class="setting-section">
			<div>
				<h2>Theme</h2>
				<p>Choose a palette. The sun moves through each one throughout the day.</p>
			</div>
			<div class="setting-controls">
				<ThemeChoices />
				<div class="field">
					<span class="field-label">Time of day</span>
					<SunModePicker />
					<span class="hint">Preview is saved in this browser only.</span>
				</div>
			</div>
		</section>

		<section class="setting-section">
			<div>
				<h2>Workflow</h2>
				<p>Set the defaults used when you dispatch work.</p>
			</div>
			<div class="setting-controls">
				<div class="field">
					<label for="default_priority">Default task priority</label>
					<select
						class="select"
						id="default_priority"
						bind:value={form.default_priority}
					>
						{#each priorities as priority}
							<option value={priority}>{priority}</option>
						{/each}
					</select>
					{#if firstFieldError(preferenceErrors, 'default_priority')}
						<span class="field-error">{firstFieldError(preferenceErrors, 'default_priority')}</span>
					{/if}
				</div>
				<div class="toggle-row">
					<div>
						<strong>Compact rows</strong>
						<span class="hint">Tighter spacing in lists</span>
					</div>
					<label class="switch">
						<input
							type="checkbox"
							checked={form.compact_view}
							onchange={previewCompact}
							aria-label="Compact rows"
						/>
						<span class="switch-track"></span>
					</label>
				</div>
			</div>
		</section>

		<section class="setting-section">
			<div>
				<h2>Notifications</h2>
				<p>Choose what reaches your inbox.</p>
			</div>
			<div class="setting-controls">
				<label class="toggle-row">
					<span><strong>Email notifications</strong><span class="hint">Updates about work assigned to you</span></span>
					<span class="switch">
						<input type="checkbox" bind:checked={form.email_notifications} aria-label="Email notifications" />
						<span class="switch-track"></span>
					</span>
				</label>
				<label class="toggle-row">
					<span><strong>Weekly digest</strong><span class="hint">A weekly summary of workspace activity</span></span>
					<span class="switch">
						<input type="checkbox" bind:checked={form.weekly_digest} aria-label="Weekly digest" />
						<span class="switch-track"></span>
					</span>
				</label>
			</div>
		</section>
		<div class="form-actions">
			<button class="button" type="submit" disabled={savingPreferences}>
				{savingPreferences ? 'Saving…' : 'Save preferences'}
			</button>
		</div>
	</form>

	<form class="password-form" onsubmit={savePassword}>
		<section class="setting-section">
			<div>
				<h2>Password</h2>
				<p>Use at least eight characters. You will stay signed in on this device.</p>
			</div>
			<div class="setting-controls">
				{#if passwordErrors.length}
					<div class="alert" role="alert">
						<ul>
							{#each passwordErrors as error}<li>{error}</li>{/each}
						</ul>
					</div>
				{/if}
				<div class="field">
					<label for="current_password">Current password</label>
					<input
						class="input"
						id="current_password"
						type="password"
						autocomplete="current-password"
						bind:value={password.current_password}
						required
					/>
				</div>
				<div class="field">
					<label for="new_password">New password</label>
					<input
						class="input"
						id="new_password"
						type="password"
						autocomplete="new-password"
						minlength="8"
						bind:value={password.new_password}
						required
					/>
				</div>
				<div class="field">
					<label for="confirm_password">Confirm new password</label>
					<input
						class="input"
						id="confirm_password"
						type="password"
						autocomplete="new-password"
						minlength="8"
						bind:value={password.confirm_password}
						required
					/>
				</div>
			</div>
		</section>
		<div class="form-actions">
			<button class="button" type="submit" disabled={savingPassword}>
				{savingPassword ? 'Updating…' : 'Update password'}
			</button>
		</div>
	</form>
{/if}

<style>
	.settings-form {
		margin-top: 14px;
	}

	.password-form {
		margin-top: 46px;
	}

	.form-actions {
		display: flex;
		padding-top: 24px;
		border-top: 1px solid var(--line);
	}

	.alert ul {
		margin: 0;
		padding-left: 18px;
	}
</style>
