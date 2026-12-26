<script lang="ts">
	import { onMount } from 'svelte';
	import { getSettings, priorities, updatePassword, updateSettings } from '#lib/api/settings';
	import type { SettingsData } from '#lib/api/types';
	import SunModePicker from '#lib/components/SunModePicker.svelte';
	import { prefsState, setCompactView, setThemeLocal } from '#lib/stores/preferences.svelte';
	import { updateTheme } from '#lib/api/settings';
	import { notify } from '#lib/stores/toasts.svelte';

	let loading = $state(true);
	let error = $state('');
	let saving = $state(false);
	let form = $state({
		default_priority: 'MED' as SettingsData['default_priority'],
		compact_view: false,
		email_notifications: true,
		weekly_digest: true
	});
	let passwordForm = $state({
		current_password: '',
		new_password: '',
		confirm_password: ''
	});
	let updatingPassword = $state(false);

	const themes = [
		{ id: 'aether', name: 'Aether Atrium', description: 'Ivory, lush emerald botanical & brass' },
		{ id: 'terrace', name: 'Terrace Canopy', description: 'Desert sand, burnt terracotta & espresso' },
		{ id: 'mist', name: 'Mist Conservatory', description: 'Glacial mist, electric cyan & abyssal navy' }
	] as const;

	onMount(async () => {
		try {
			const settings = await getSettings();
			form = {
				default_priority: settings.default_priority,
				compact_view: settings.compact_view,
				email_notifications: settings.email_notifications,
				weekly_digest: settings.weekly_digest
			};
			setCompactView(form.compact_view);
		} catch (reason) {
			error = reason instanceof Error ? reason.message : 'Could not load settings.';
		} finally {
			loading = false;
		}
	});

	async function save(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		saving = true;
		try {
			await updateSettings({
				default_priority: form.default_priority,
				compact_view: form.compact_view,
				email_notifications: form.email_notifications,
				weekly_digest: form.weekly_digest
			});
			setCompactView(form.compact_view);
			notify('Preferences saved.', 'success');
		} catch (reason) {
			notify(reason instanceof Error ? reason.message : 'Preferences could not be saved.', 'error');
		} finally {
			saving = false;
		}
	}

	async function chooseTheme(theme: SettingsData['theme']): Promise<void> {
		const previous = prefsState.theme;
		setThemeLocal(theme);
		try {
			await updateTheme(theme);
		} catch (reason) {
			setThemeLocal(previous);
			notify(reason instanceof Error ? reason.message : 'Theme could not be saved.', 'error');
		}
	}

	async function changePassword(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		updatingPassword = true;
		try {
			await updatePassword(passwordForm);
			passwordForm = { current_password: '', new_password: '', confirm_password: '' };
			notify('Password updated successfully.', 'success');
		} catch (reason) {
			notify(reason instanceof Error ? reason.message : 'Password could not be updated.', 'error');
		} finally {
			updatingPassword = false;
		}
	}
</script>

<svelte:head><title>Settings · DeleGate</title></svelte:head>

<div class="settings-page">
	<header><h1>Settings</h1><p>How DeleGate looks and behaves for you.</p></header>

	{#if loading}
		<p class="muted">Loading settings…</p>
	{:else if error}
		<div class="error-banner" role="alert">{error}</div>
	{:else}
		<form onsubmit={save} class="settings-form">
			<section class="settings-row">
				<div class="setting-copy"><h2>Theme</h2><p>The palette follows the sun by default. Changes apply right away and follow you to other devices.</p></div>
				<div class="setting-controls">
					<div class="theme-card-grid">
						{#each themes as theme}
							<button
								type="button"
								class={prefsState.theme === theme.id ? 'theme-card active' : 'theme-card'}
								data-theme={theme.id}
								onclick={() => void chooseTheme(theme.id)}
							>
								<span class="theme-stripe" aria-hidden="true"><i></i><i></i><i></i><i></i></span>
								<strong>{theme.name}</strong>
								<small>{theme.description}</small>
							</button>
						{/each}
					</div>
					<div class="sun-setting"><span class="label">Time of day</span><SunModePicker /><small>Preview is saved in this browser only.</small></div>
					<label class="toggle-row"><span><strong>Compact rows</strong><small>Tighter spacing in lists</small></span><span class="switch"><input type="checkbox" bind:checked={form.compact_view} onchange={() => setCompactView(form.compact_view)} aria-label="Compact rows" /><span class="switch-track"></span></span></label>
				</div>
			</section>

			<section class="settings-row">
				<div class="setting-copy"><h2>Workspace</h2><p>What opens when you sign in and what new tasks start with.</p></div>
				<div class="setting-controls">
					<div class="field"><label for="default-priority">Default task priority</label><select id="default-priority" class="select" bind:value={form.default_priority}>{#each priorities as priority}<option value={priority}>{priority}</option>{/each}</select></div>
				</div>
			</section>

			<section class="settings-row">
				<div class="setting-copy"><h2>Notifications</h2><p>Choose what reaches your inbox.</p></div>
				<div class="setting-controls">
					<label class="toggle-row"><span><strong>Email notifications</strong><small>Get an email when a task is assigned to you.</small></span><span class="switch"><input type="checkbox" bind:checked={form.email_notifications} aria-label="Email notifications" /><span class="switch-track"></span></span></label>
					<label class="toggle-row"><span><strong>Weekly digest</strong><small>A Monday summary of your delegation activity.</small></span><span class="switch"><input type="checkbox" bind:checked={form.weekly_digest} aria-label="Weekly digest" /><span class="switch-track"></span></span></label>
				</div>
			</section>
			<div class="settings-save"><button class="btn" type="submit" disabled={saving}>{saving ? 'Saving…' : 'Save preferences'}</button></div>
		</form>

		<form onsubmit={changePassword} class="settings-form password-form">
			<section class="settings-row">
				<div class="setting-copy"><h2>Password</h2><p>Use at least 8 characters. You'll stay signed in on this device.</p></div>
				<div class="setting-controls">
					<div class="field"><label for="current-password">Current password</label><input id="current-password" class="input" type="password" autocomplete="current-password" bind:value={passwordForm.current_password} required /></div>
					<div class="field"><label for="new-password">New password</label><input id="new-password" class="input" type="password" autocomplete="new-password" minlength="8" bind:value={passwordForm.new_password} required /></div>
					<div class="field"><label for="confirm-password">Confirm new password</label><input id="confirm-password" class="input" type="password" autocomplete="new-password" minlength="8" bind:value={passwordForm.confirm_password} required /></div>
				</div>
			</section>
			<div class="settings-save"><button class="btn" type="submit" disabled={updatingPassword}>{updatingPassword ? 'Updating…' : 'Update password'}</button></div>
		</form>
	{/if}
</div>
