<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import AuthAside from '#lib/components/AuthAside.svelte';
	import { login } from '#lib/api/auth';
	import { fieldMessages, messageFromError } from '#lib/api/form-errors';
	import { authState, bootstrapAuth, setAuthMe } from '#lib/stores/auth.svelte';
	import { initializePreferences } from '#lib/stores/preferences.svelte';
	import { refreshProjects } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

	let username = $state('');
	let password = $state('');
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

	function nextPath(): string {
		const next = page.url.searchParams.get('next');
		return next?.startsWith('/') && !next.startsWith('#lib//') ? next : '/';
	}

	async function submit(event: SubmitEvent): Promise<void> {
		event.preventDefault();
		submitting = true;
		errorMessage = '';
		errors = {};
		try {
			await bootstrapAuth();
			const me = await login(username.trim(), password);
			setAuthMe(me);
			initializePreferences(me.settings);
			await refreshProjects().catch((error: unknown) => {
				notify(messageFromError(error, 'Projects could not be loaded.'), 'warning');
			});
			await goto(nextPath());
		} catch (error) {
			errorMessage = messageFromError(error, 'Could not sign in.');
			errors = {
				username: fieldMessages(error, 'username'),
				password: fieldMessages(error, 'password')
			};
		} finally {
			submitting = false;
		}
	}
</script>

<svelte:head>
	<title>Sign in · DeleGate</title>
</svelte:head>

<div class="auth-layout">
	<AuthAside />
	<main class="auth-form-wrap">
		<form class="auth-form" onsubmit={submit}>
			<p class="eyebrow">Welcome back</p>
			<h1>Sign in</h1>
			<p>Return to your projects and shared work.</p>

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
				<label for="password">Password</label>
				<div class="password-control">
					<input
						class="input"
						id="password"
						name="password"
						type={showPassword ? 'text' : 'password'}
						autocomplete="current-password"
						bind:value={password}
						aria-invalid={fieldError('password') ? 'true' : undefined}
						aria-describedby={fieldError('password') ? 'password-error' : undefined}
						required
					/>
					<button class="password-toggle" type="button" onclick={() => (showPassword = !showPassword)}>
						{showPassword ? 'Hide' : 'Show'}
					</button>
				</div>
				{#if fieldError('password')}<span class="field-error" id="password-error">{fieldError('password')}</span>{/if}
			</div>

			<button class="button" type="submit" disabled={submitting}>
				{submitting ? 'Signing in…' : 'Sign in'}
			</button>
			<p class="auth-foot">New to DeleGate? <a href="/register">Create an account</a></p>
			{#if authState.status === 'error'}<span class="hint">The API will be checked again when you submit.</span>{/if}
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
