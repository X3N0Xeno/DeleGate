<script lang="ts">
	import { afterNavigate } from '$app/navigation';
	import { onMount, type Snippet } from 'svelte';
	import { page } from '$app/state';
	import { goto } from '$app/navigation';
	import { logout } from '#lib/api/auth';
	import { updateTheme } from '#lib/api/settings';
	import AuthThemeSwitcher from '#lib/components/AuthThemeSwitcher.svelte';
	import IconSprite from '#lib/components/IconSprite.svelte';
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
	import type { Theme } from '#lib/api/types';
	import '#lib/styles/legacy.css';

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

	onMount(() => {
		const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
		const finePointer = window.matchMedia('(hover: hover)').matches;
		if (reduceMotion || !finePointer) return;

		const root = document.documentElement;
		const body = document.body;
		let rafId = 0;
		let mouseX = -1000;
		let mouseY = -1000;

		const updateGlow = () => {
			root.style.setProperty('--cursor-x', `${mouseX}px`);
			root.style.setProperty('--cursor-y', `${mouseY}px`);
			rafId = 0;
		};

		const clearCursorState = () => {
			body.classList.remove('has-cursor', 'cursor-is-hover', 'cursor-is-text', 'cursor-is-down');
		};

		const onPointerMove = (event: PointerEvent) => {
			if (event.pointerType === 'touch') return;
			mouseX = event.clientX;
			mouseY = event.clientY;
			body.classList.add('has-cursor');
			const dot = document.getElementById('cursor-dot');
			if (dot) dot.style.transform = `translate3d(${mouseX}px, ${mouseY}px, 0)`;

			const target = event.target instanceof Element ? event.target : null;
			const isTextInput = !!target?.matches(
				'input:not([type="checkbox"]):not([type="radio"]):not([type="submit"]):not([type="button"]), textarea, [contenteditable]'
			);
			const isInteractive =
				!isTextInput &&
				!!target?.closest(
					'a, button, [role="button"], [role="radio"], summary, label, input[type="checkbox"], input[type="radio"], select, .pill, .gate-pill, .seg-opt, .row-title, [data-open-drawer], [data-drawer-close], [data-copy-link]'
				);

			body.classList.toggle('cursor-is-text', isTextInput);
			body.classList.toggle('cursor-is-hover', isInteractive);
			if (!rafId) rafId = window.requestAnimationFrame(updateGlow);
		};
		const onPointerDown = (event: PointerEvent) => {
			if (event.pointerType !== 'touch') body.classList.add('cursor-is-down');
		};
		const onPointerUp = () => body.classList.remove('cursor-is-down');

		window.addEventListener('pointermove', onPointerMove, { passive: true });
		window.addEventListener('pointerdown', onPointerDown, { passive: true });
		window.addEventListener('pointerup', onPointerUp, { passive: true });
		document.addEventListener('pointerleave', clearCursorState);

		return () => {
			if (rafId) window.cancelAnimationFrame(rafId);
			window.removeEventListener('pointermove', onPointerMove);
			window.removeEventListener('pointerdown', onPointerDown);
			window.removeEventListener('pointerup', onPointerUp);
			document.removeEventListener('pointerleave', clearCursorState);
			clearCursorState();
		};
	});

	afterNavigate(() => {
		document.body.classList.remove('cursor-is-hover', 'cursor-is-text', 'cursor-is-down');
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

	async function changeTheme(theme: Theme): Promise<void> {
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

<IconSprite />
<div class="cursor-glow" aria-hidden="true"></div>
<div class="cursor-dot" id="cursor-dot" aria-hidden="true"></div>
<a class="skip" href="#main">Skip to content</a>

{#if isPublicPath}
	<div class="ambient-sky" aria-hidden="true"></div>
	{@render children()}
{:else if !bootComplete || authState.status === 'loading'}
	<main class="loading-state" aria-live="polite">
		<a class="brand" href="/">
			<svg class="ico" aria-hidden="true"><use href="#i-mark" /></svg>
			DeleGate
		</a>
		<p>Opening your workspace…</p>
	</main>
{:else if authState.status === 'authenticated'}
	<div class="ambient-sky" aria-hidden="true"></div>
	<div class="app">
		<div class="main">
			<header class="topbar">
				<div class="topbar-start">
					<a class="brand" href="/" aria-label="DeleGate dashboard">
						<svg class="ico" aria-hidden="true"><use href="#i-mark" /></svg>
						DeleGate
					</a>

					<details class="menu project-menu">
						<summary class="project-summary" aria-label="Select project">
							<span class="project-current-name">
								{projectsState.items.find((project) => project.id === projectsState.activeProjectId)?.name ?? 'Select project'}
							</span>
							<svg class="ico" aria-hidden="true"><use href="#i-chevron" /></svg>
						</summary>
						<div class="menu-panel project-menu-panel">
							<div class="menu-who">
								<strong>Projects</strong>
								<span>{projectsState.items.length} available</span>
							</div>
							<div class="project-menu-list">
								{#each projectsState.items as project (project.id)}
									<a
										class={projectsState.activeProjectId === project.id ? 'nav-link is-active' : 'nav-link'}
										href={`/projects/${project.id}`}
										aria-current={projectsState.activeProjectId === project.id ? 'page' : undefined}
									>
										<span class="nav-link-text">{project.name}</span>
										{#if projectsState.activeProjectId === project.id}<span class="menu-check" aria-hidden="true">✓</span>{/if}
									</a>
								{:else}
									<span class="hint project-empty">No accessible projects yet</span>
								{/each}
							</div>
							<div class="menu-rule"></div>
							<a class="nav-link" href="/projects?create=grove">
								<svg class="ico" aria-hidden="true"><use href="#i-plus" /></svg>
								<span class="nav-link-text">New Grove</span>
							</a>
						</div>
					</details>

					<nav class="topbar-nav" aria-label="Main navigation">
						<a class="nav-link" href="/" aria-label="Dashboard" aria-current={page.url.pathname === '/' ? 'page' : undefined}>
							<svg class="ico" aria-hidden="true"><use href="#i-mark" /></svg>
							<span class="nav-link-text">Dashboard</span>
						</a>
						<a class="nav-link" href="/pool" aria-label="Task Pool" aria-current={page.url.pathname.startsWith('/pool') ? 'page' : undefined}>
							<svg class="ico" aria-hidden="true"><use href="#i-gate" /></svg>
							<span class="nav-link-text">Pool</span>
						</a>
						<a class="nav-link" href="/schedule" aria-label="Schedule" aria-current={page.url.pathname.startsWith('/schedule') ? 'page' : undefined}>
							<svg class="ico" aria-hidden="true"><use href="#i-calendar" /></svg>
							<span class="nav-link-text">Schedule</span>
						</a>
						<a class="nav-link" href="/projects" aria-label="Projects" aria-current={page.url.pathname.startsWith('/projects') ? 'page' : undefined}>
							<svg class="ico" aria-hidden="true"><use href="#i-board" /></svg>
							<span class="nav-link-text">Projects</span>
						</a>
					</nav>
				</div>

				<div class="topbar-tools">
					<details class="menu sun-menu">
						<summary aria-label="Time of day">
							<svg class="ico ico-sun" aria-hidden="true" viewBox="0 0 24 24">
								<circle cx="12" cy="12" r="4" />
								<path d="M12 3v2M12 19v2M3 12h2M19 12h2M5.6 5.6 7 7M17 17l1.4 1.4M18.4 5.6 17 7M7 17l-1.4 1.4" />
							</svg>
							<span class="menu-name">Sun · {prefsState.sunMode}</span>
						</summary>
						<div class="menu-panel sun-panel">
							<p class="sun-head"><strong>Time of day</strong><span>Following your local sun</span></p>
							<SunModePicker />
						</div>
					</details>
					<AuthThemeSwitcher onThemeChange={changeTheme} />
					<details class="menu">
						<summary aria-label="Account menu">
							<span class="menu-name">{authState.me?.user.full_name || authState.me?.user.username}</span>
							<svg class="ico" aria-hidden="true"><use href="#i-chevron" /></svg>
						</summary>
						<div class="menu-panel">
							<div class="menu-who">
								<strong>{authState.me?.user.full_name || authState.me?.user.username}</strong>
								<span>@{authState.me?.user.username}</span>
							</div>
							<a class="nav-link" href="/profile" aria-current={page.url.pathname.startsWith('/profile') ? 'page' : undefined}>
								<svg class="ico" aria-hidden="true"><use href="#i-user" /></svg> Profile
							</a>
							<a class="nav-link" href="/settings" aria-current={page.url.pathname.startsWith('/settings') ? 'page' : undefined}>
								<svg class="ico" aria-hidden="true"><use href="#i-sliders" /></svg> Settings
							</a>
							<div class="menu-rule"></div>
							<button class="nav-link" type="button" onclick={signOut}>
								<svg class="ico" aria-hidden="true"><use href="#i-out" /></svg> Sign out
							</button>
						</div>
					</details>
				</div>
			</header>
			<main id="main">{@render children()}</main>
		</div>
	</div>
{:else if authState.status === 'error'}
	<main id="main" class="loading-state">
		<h1 class="page-title">DeleGate is not responding</h1>
		<p class="muted">{authState.error}</p>
		<button class="btn" type="button" onclick={retryBootstrap}>Retry connection</button>
		<a href="/login">Continue to sign in</a>
	</main>
{:else}
	<main id="main" class="loading-state" aria-live="polite">
		<p>Taking you to sign in…</p>
	</main>
{/if}

<ToastHost />

<style>
	.project-empty {
		display: block;
		padding: 6px 10px;
	}

	.topbar-nav {
		display: flex;
		align-items: center;
		gap: 2px;
		min-width: 0;
	}

	.topbar-nav .nav-link {
		width: auto;
		white-space: nowrap;
	}

	.topbar-tools {
		display: flex;
		align-items: center;
		gap: 16px;
	}

	.sun-panel {
		right: 0;
		width: min(390px, calc(100vw - 28px));
	}

	.sun-head {
		display: flex;
		justify-content: space-between;
		gap: 12px;
		margin-bottom: 12px;
		font-size: var(--fs-sm);
	}

	.sun-head span {
		color: var(--ink-3);
		font-size: var(--fs-xs);
	}

	.loading-state {
		display: grid;
		min-height: 100vh;
		place-content: center;
		gap: 16px;
		padding: 24px;
		text-align: center;
	}

	.loading-state .brand {
		justify-content: center;
	}

	@media (max-width: 1000px) {
		.topbar-nav .nav-link-text {
			display: none;
		}

		.topbar-nav .nav-link {
			padding-inline: 8px;
		}
	}

	@media (max-width: 720px) {
		.topbar-start {
			gap: 8px;
		}

		.topbar-nav {
			gap: 0;
		}

		.topbar-tools {
			gap: 8px;
		}

	}
</style>
