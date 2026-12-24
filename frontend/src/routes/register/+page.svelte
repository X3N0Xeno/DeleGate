<script lang="ts">
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import AuthAside from '#lib/components/AuthAside.svelte';
	import AuthThemeSwitcher from '#lib/components/AuthThemeSwitcher.svelte';
	import { register } from '#lib/api/auth';
	import { fieldMessages, messageFromError } from '#lib/api/form-errors';
	import { bootstrapAuth, setAuthMe } from '#lib/stores/auth.svelte';
	import { initializePreferences } from '#lib/stores/preferences.svelte';
	import { refreshProjects } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';

	let username = $state('');
	let password1 = $state('');
	let password2 = $state('');
	let showPassword1 = $state(false);
	let showPassword2 = $state(false);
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

<div class="auth">
	<AuthAside />
	<main class="auth-main" id="main">
		<div class="auth-form">
			<a class="brand auth-brand-mobile" href="/login">
				<svg class="ico" aria-hidden="true"><use href="#i-mark" /></svg>
				DeleGate
			</a>
			<h1>Create your account</h1>
			<p>It takes a username and a password.</p>

			{#if errorMessage}<p class="note note-danger mt-lg" role="alert">{errorMessage}</p>{/if}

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
					<span class="hint">Required. 150 characters or fewer. Letters, digits and @/./+/-/_ only.</span>
				</div>

				<div class="field">
					<label for="password1">Password</label>
					<div class="pw">
						<input
							class="input"
							id="password1"
							name="password1"
							type={showPassword1 ? 'text' : 'password'}
							autocomplete="new-password"
							minlength="8"
							bind:value={password1}
							aria-invalid={fieldError('password1') ? 'true' : undefined}
							aria-describedby={fieldError('password1') ? 'password1-error' : undefined}
							required
						/>
						<button
							class="icon-btn"
							type="button"
							aria-label={showPassword1 ? 'Hide password' : 'Show password'}
							aria-pressed={showPassword1}
							onclick={() => (showPassword1 = !showPassword1)}
						>
							<svg class="ico" aria-hidden="true"><use href={showPassword1 ? '#i-eyeoff' : '#i-eye'} /></svg>
						</button>
					</div>
					{#if fieldError('password1')}<span class="field-error" id="password1-error">{fieldError('password1')}</span>{/if}
				</div>

				<div class="field">
					<label for="password2">Confirm password</label>
					<div class="pw">
						<input
							class="input"
							id="password2"
							name="password2"
							type={showPassword2 ? 'text' : 'password'}
							autocomplete="new-password"
							minlength="8"
							bind:value={password2}
							aria-invalid={fieldError('password2') ? 'true' : undefined}
							aria-describedby={fieldError('password2') ? 'password2-error' : undefined}
							required
						/>
						<button
							class="icon-btn"
							type="button"
							aria-label={showPassword2 ? 'Hide password' : 'Show password'}
							aria-pressed={showPassword2}
							onclick={() => (showPassword2 = !showPassword2)}
						>
							<svg class="ico" aria-hidden="true"><use href={showPassword2 ? '#i-eyeoff' : '#i-eye'} /></svg>
						</button>
					</div>
					{#if fieldError('password2')}<span class="field-error" id="password2-error">{fieldError('password2')}</span>{/if}
				</div>

				<button class="btn btn-block btn-lg" type="submit" disabled={submitting}>
					{submitting ? 'Creating account…' : 'Create account'}
				</button>
			</form>
			<p class="auth-alt">Already have an account? <a href="/login">Sign in</a></p>
		</div>
		<div class="auth-corner"><AuthThemeSwitcher /></div>
	</main>
</div>
