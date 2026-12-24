<script lang="ts">
	import { onMount, type Snippet } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { logout } from '#lib/api/auth';
	import { updateTheme } from '#lib/api/settings';
	import ToastHost from '#lib/components/ToastHost.svelte';
	import SunModePicker from '#lib/components/SunModePicker.svelte';
	import { authState, bootstrapAuth, clearAuth } from '#lib/stores/auth.svelte';
	import {
		prefsState,
		initializePreferences,
		initializePublicPreferences,
		setThemeLocal
	} from '#lib/stores/preferences.svelte';
	import { clearWorkspace, projectsState, refreshWorkspace } from '#lib/stores/projects.svelte';
	import { notify } from '#lib/stores/toasts.svelte';
	import { priorities } from '#lib/api/settings';
	import type { Theme } from '#lib/api/types';
	import '#lib/styles/tokens.css';

	let { children }: { children: Snippet } = $props();
	let bootComplete = $state(false);
	let isPublicPath = $derived(
		page.url.pathname === '/login' || page.url.pathname === '/register'
	);
	let pageTitle = $derived.by(() => {
		const path = page.url.pathname;
		if (path === '/') return 'Dashboard';
		if (path.startsWith('/pool')) return 'Pool';
		if (path.startsWith('/schedule')) return 'Schedule';
		if (path.startsWith('/projects')) return 'Projects';
		if (path.startsWith('/profile')) return 'Profile';
		if (path.startsWith('/settings')) return 'Settings';
		return 'Workspace';
	});

	onMount(async () => {
		try {
			const me = await bootstrapAuth();
			if (me.authenticated) {
				initializePreferences(me.settings);
				await refreshWorkspace().catch((error: unknown) => {
					notify(error instanceof Error ? error.message : 'Workspace could not be loaded.', 'warning');
				});
			} else {
				initializePublicPreferences();
			}
		} catch {
			initializePublicPreferences();
		} finally {
			bootComplete = true;
		}
	});

	$effect(() => {
		if (!bootComplete || isPublicPath || authState.status !== 'anonymous') return;
		const next = `${page.url.pathname}${page.url.search}`;
		void goto(`/login?next=${encodeURIComponent(next)}`, { replaceState: true });
	});

	async function changeTheme(event: Event): Promise<void> {
		const select = event.currentTarget as HTMLSelectElement;
		const theme = select.value as Theme;
		const previous = prefsState.theme;
		setThemeLocal(theme);
		try {
			await updateTheme(theme);
		} catch (error) {
			setThemeLocal(previous);
			notify(error instanceof Error ? error.message : 'Theme could not be saved.', 'error');
		}
	}

	async function signOut(): Promise<void> {
		try {
			await logout();
			clearAuth();
			clearWorkspace();
			await goto('/login');
		} catch (error) {
			notify(error instanceof Error ? error.message : 'Could not sign out.', 'error');
		}
	}

	async function retryBootstrap(): Promise<void> {
		bootComplete = false;
		try {
			const me = await bootstrapAuth();
			if (me.authenticated) {
				initializePreferences(me.settings);
				await refreshWorkspace();
			}
		} catch (error) {
			notify(error instanceof Error ? error.message : 'Could not reach DeleGate.', 'error');
		} finally {
			bootComplete = true;
		}
	}
</script>

<svelte:head>
	<title>{pageTitle} · DeleGate</title>
	<meta
		name="description"
		content="A calm, solar-aware workspace for delegated project work."
	/>
</svelte:head>

{#if isPublicPath}
	<div class="ambient-sky" aria-hidden="true"></div>
	{@render children()}
{:else if !bootComplete || authState.status === 'loading'}
	<main class="loading-state" aria-live="polite">
		<a class="brand" href="/"><span class="brand-mark" aria-hidden="true">D</span> DeleGate</a>
		<p>Opening your workspace…</p>
	</main>
{:else if authState.status === 'authenticated'}
	<div class="ambient-sky" aria-hidden="true"></div>
	<div class="app-shell">
		<aside class="sidebar" aria-label="Workspace navigation">
			<a class="brand" href="/" aria-label="DeleGate dashboard">
				<span class="brand-mark" aria-hidden="true">D</span> DeleGate
			</a>

			<nav class="nav-group" aria-label="Main navigation">
				<span class="nav-label">Workspace</span>
				<a class="nav-link" href="/" aria-current={page.url.pathname === '/' ? 'page' : undefined}>
					<span class="nav-glyph" aria-hidden="true">01</span> Dashboard
				</a>
				<a class="nav-link" href="/pool" aria-current={page.url.pathname.startsWith('/pool') ? 'page' : undefined}>
					<span class="nav-glyph" aria-hidden="true">02</span> Pool
				</a>
				<a class="nav-link" href="/schedule" aria-current={page.url.pathname.startsWith('/schedule') ? 'page' : undefined}>
					<span class="nav-glyph" aria-hidden="true">03</span> Schedule
				</a>
				<a class="nav-link" href="/projects" aria-current={page.url.pathname.startsWith('/projects') ? 'page' : undefined}>
					<span class="nav-glyph" aria-hidden="true">04</span> Projects
				</a>
			</nav>

			<section class="nav-group" aria-label="Accessible projects">
				<span class="nav-label">Projects · {projectsState.items.length}</span>
				<div class="sidebar-projects">
					{#each projectsState.items as project (project.id)}
						<a
							class={projectsState.activeProjectId === project.id ? 'sidebar-project-link active-project' : 'sidebar-project-link'}
							aria-current={projectsState.activeProjectId === project.id ? 'page' : undefined}
							href={`/projects/${project.id}`}
							title={project.name}
						>
							{project.name}
						</a>
					{:else}
						<span class="hint" style="padding: 6px 10px">No accessible projects yet</span>
					{/each}
				</div>
			</section>

			<div class="sidebar-bottom">
				<a class="nav-link" href="/profile" aria-current={page.url.pathname.startsWith('/profile') ? 'page' : undefined}>
					<span class="nav-glyph" aria-hidden="true">P</span> Profile
				</a>
				<a class="nav-link" href="/settings" aria-current={page.url.pathname.startsWith('/settings') ? 'page' : undefined}>
					<span class="nav-glyph" aria-hidden="true">S</span> Settings
				</a>
				<div class="sidebar-user">
					{authState.me?.user.full_name}
					<small>@{authState.me?.user.username}</small>
				</div>
				<button class="button button-quiet" type="button" onclick={signOut}>Sign out</button>
			</div>
		</aside>

		<div class="workspace-main">
			<header class="topbar">
				<div class="topbar-title">{pageTitle}</div>
				<div class="topbar-controls">
					<label class="sr-only" for="quick-theme">Theme</label>
					<select id="quick-theme" class="select quick-theme" value={prefsState.theme} onchange={changeTheme}>
						<option value="aether">Aether</option>
						<option value="terrace">Terrace</option>
						<option value="mist">Mist</option>
					</select>
					<details class="sun-menu">
						<summary class="button button-quiet">Sun · {prefsState.sunMode}</summary>
						<div class="sun-panel">
							<SunModePicker />
						</div>
					</details>
				</div>
			</header>
			<main id="main" class="content">
				{@render children()}
			</main>
		</div>
	</div>
{:else if authState.status === 'error'}
	<main class="loading-state">
		<h1 class="page-title">DeleGate is not responding</h1>
		<p class="muted">{authState.error}</p>
		<button class="button" type="button" onclick={retryBootstrap}>Retry connection</button>
		<a href="/login">Continue to sign in</a>
	</main>
{:else}
	<main class="loading-state" aria-live="polite">
		<p>Taking you to sign in…</p>
	</main>
{/if}

<ToastHost />

<style>
	.sr-only {
		position: absolute;
		width: 1px;
		height: 1px;
		overflow: hidden;
		clip: rect(0, 0, 0, 0);
		white-space: nowrap;
	}

	.quick-theme {
		width: auto;
		min-width: 116px;
		min-height: 34px;
		padding-top: 5px;
		padding-bottom: 5px;
	}

	.sidebar-project-link.active-project {
		background: var(--accent-soft);
		color: var(--accent);
	}

	.sun-menu {
		position: relative;
	}

	.sun-menu summary {
		list-style: none;
	}

	.sun-menu summary::-webkit-details-marker {
		display: none;
	}

	.sun-panel {
		position: absolute;
		z-index: 20;
		top: calc(100% + 10px);
		right: 0;
		width: min(390px, calc(100vw - 32px));
		padding: 15px;
		border: 1px solid var(--line);
		border-radius: var(--r-lg);
		background: var(--glass);
		backdrop-filter: var(--glass-blur);
		box-shadow: 0 16px 36px color-mix(in srgb, var(--ink) 15%, transparent);
	}
</style>
