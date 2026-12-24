<script lang="ts">
	import { onMount } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import AuthAside from '#lib/components/AuthAside.svelte';
	import AuthThemeSwitcher from '#lib/components/AuthThemeSwitcher.svelte';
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

<div class="auth">
	<AuthAside />
	<main class="auth-main" id="main">
		<div class="auth-form">
			<a class="brand auth-brand-mobile" href="/login">
				<svg class="ico" aria-hidden="true" viewBox="0 0 24 24">
					<path d="M4.5 20.5V9a7.5 7.5 0 0 1 15 0v11.5" />
					<path d="M9 20.5V10a3 3 0 0 1 6 0v10.5" />
				</svg>
				DeleGate
			</a>
			<h1>Sign in</h1>
			<p>Pick up where you left off.</p>

			{#if errorMessage}<div class="note note-danger mt-lg" role="alert">{errorMessage}</div>{/if}

			<form onsubmit={submit}>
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
					<div class="pw">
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
						<button
							class="icon-btn"
							type="button"
							aria-label={showPassword ? 'Hide password' : 'Show password'}
							aria-pressed={showPassword}
							onclick={() => (showPassword = !showPassword)}
						>
							{#if showPassword}
								<svg class="ico" aria-hidden="true" viewBox="0 0 24 24">
									<path d="M3 3l18 18" />
									<path d="M10.6 10.6a2 2 0 0 0 2.8 2.8" />
									<path d="M9.9 5.2A10.7 10.7 0 0 1 12 5c5.5 0 9 7 9 7a15.7 15.7 0 0 1-3.1 3.9" />
									<path d="M6.2 6.2C3.9 7.8 3 12 3 12s3.5 7 9 7a10 10 0 0 0 4-.8" />
								</svg>
							{:else}
								<svg class="ico" aria-hidden="true" viewBox="0 0 24 24">
									<path d="M2.5 12s3.5-7 9.5-7 9.5 7 9.5 7-3.5 7-9.5 7-9.5-7-9.5-7Z" />
									<circle cx="12" cy="12" r="3" />
								</svg>
							{/if}
						</button>
					</div>
					{#if fieldError('password')}<span class="field-error" id="password-error">{fieldError('password')}</span>{/if}
				</div>

				<button class="button button-block button-lg" type="submit" disabled={submitting}>
					{submitting ? 'Signing in…' : 'Sign in'}
				</button>
			</form>
			<p class="auth-alt">New to DeleGate? <a href="/register">Create an account</a></p>
			{#if authState.status === 'error'}<span class="hint">The API will be checked again when you submit.</span>{/if}
		</div>
		<div class="auth-corner"><AuthThemeSwitcher /></div>
	</main>
</div>
