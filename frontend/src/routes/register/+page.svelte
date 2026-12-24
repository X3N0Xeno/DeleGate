<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AuthAside from '#lib/components/AuthAside.svelte';
	import { register } from '#lib/api/auth';
	import { fieldMessages, messageFromError } from '#lib/api/form-errors';
	import { bootstrapAuth, setAuthMe } from '#lib/stores/auth.svelte';
	import { initializePreferences } from '#lib/stores/preferences.svelte';
	import { refreshProjects } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

	let username = $state('');
	let password1 = $state('');
	let password2 = $state('');
	let showPassword = $state(false);
	let submitting = $state(false);
	let errorMessage = $state('');
	let errors = $state<Record<string, string[]>>({});

	onMount(() => {
		void bootstrapAuth()
			.then((me) => {
				if (me.authenticated) void goto('/');
			})
			.catch(() => {
				// The submit handler retries bootstrap before it attempts a POST.
			});
	});

	function fieldError(name: string): string {
		return errors[name]?.[0] ?? '';
	}

	async function submit(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		errorMessage = '';
		errors = {};
		if (password1 !== password2) {
			errors = { password2: ['The two passwords do not match.'] };
			return;
		}
		if (password1.length < 8) {
			errors = { password1: ['Use at least 8 characters.'] };
			return;
		}

		submitting = true;
		try {
			await bootstrapAuth();
			const me = await register(username.trim(), password1, password2);
			setAuthMe(me);
			initializePreferences(me.settings);
			await refreshProjects().catch((error: unknown) => {
				notify(messageFromError(error, 'Projects could not be loaded.'), 'warning');
			});
			await goto('/');
		} catch (error) {
			errorMessage = messageFromError(error, 'Could not create the account.');
			errors = {
				username: fieldMessages(error, 'username'),
				password1: fieldMessages(error, 'password1'),
				password2: fieldMessages(error, 'password2')
			};
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>Create account · DeleGate</title>
</svelte:head>

<div class="auth-layout">
	<AuthAside />
	<main class="auth-form-wrap">
		<form class="auth-form" onsubmit={submit}>
			<p class="eyebrow">A place to begin</p>
			<h1>Create your account</h1>
			<p>Start with a name and a strong password.</p>

			{#if errorMessage}<div class="alert" role="alert">{errorMessage}</div>{/if}

			<div class="field">
				<label for="username">Username</label>
				<input
					class="input"
					id="username"
					name="username"
					autocomplete="username"
					bind:value={username}
					aria-invalid={fieldError('username') ? 'true' : undefined}
					aria-describedby={fieldError('username') ? 'username-error' : undefined}
					required
				/>
				{#if fieldError('username')}<span class="field-error" id="username-error">{fieldError('username')}</span>{/if}
			</div>

			<div class="field">
				<label for="password1">Password</label>
				<input
					class="input"
					id="password1"
					name="password1"
					type={showPassword ? 'text' : 'password'}
					autocomplete="new-password"
					minlength="8"
					bind:value={password1}
					aria-invalid={fieldError('password1') ? 'true' : undefined}
					aria-describedby={fieldError('password1') ? 'password1-error' : undefined}
					required
				/>
				{#if fieldError('password1')}<span class="field-error" id="password1-error">{fieldError('password1')}</span>{/if}
			</div>

			<div class="field">
				<label for="password2">Confirm password</label>
				<div class="password-control">
					<input
						class="input"
						id="password2"
						name="password2"
						type={showPassword ? 'text' : 'password'}
						autocomplete="new-password"
						minlength="8"
						bind:value={password2}
						aria-invalid={fieldError('password2') ? 'true' : undefined}
						aria-describedby={fieldError('password2') ? 'password2-error' : undefined}
						required
					/>
					<button class="password-toggle" type="button" onclick={() => (showPassword = !showPassword)}>
						{showPassword ? 'Hide' : 'Show'}
					</button>
				</div>
				{#if fieldError('password2')}<span class="field-error" id="password2-error">{fieldError('password2')}</span>{/if}
			</div>

			<button class="button" type="submit" disabled={submitting}>
				{submitting ? 'Creating account…' : 'Create account'}
			</button>
			<p class="auth-foot">Already have an account? <a href="/login">Sign in</a></p>
		</form>
	</main>
</div>

<style>
	.password-control {
		position: relative;
	}

	.password-control .input {
		padding-right: 58px;
	}

	.password-toggle {
		position: absolute;
		top: 2px;
		right: 4px;
		height: 34px;
		padding: 0 7px;
		border: 0;
		background: transparent;
		color: var(--ink-2);
		font-size: var(--fs-xs);
	}
</style>
