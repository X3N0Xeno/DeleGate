<script lang="ts">
	import { authState } from '#lib/stores/auth.svelte';
	import { projectsState } from '#lib/stores/projects.svelte';
</script>

<svelte:head>
	<title>Dashboard · DeleGate</title>
</svelte:head>

<header class="page-head">
	<div>
		<p class="eyebrow">Workspace overview</p>
		<h1 class="page-title">Good work, {authState.me?.user.first_name || authState.me?.user.username}.</h1>
		<p class="page-sub">Your workspace is ready. This dashboard is a quiet starting point while the board experience is being built.</p>
	</div>
</header>

<section class="panel dashboard-intro">
	<p class="display-serif">Make room for the work that matters.</p>
	<p class="muted">Choose a project or head to the pool to see what is ready to be claimed.</p>
</section>

<div class="summary-grid">
	<section class="panel">
		<p class="eyebrow">Accessible projects</p>
		<div class="placeholder-stat">
			<strong>{projectsState.items.length}</strong>
			<span class="muted">projects in your workspace</span>
		</div>
		<a href="/projects">Browse projects →</a>
	</section>
	<section class="panel">
		<p class="eyebrow">Your account</p>
		<div class="placeholder-stat">
			<strong>{authState.me?.user.full_name}</strong>
		</div>
		<p class="hint mono">@{authState.me?.user.username}</p>
		<a href="/profile">Edit your profile →</a>
	</section>
</div>

<style>
	.dashboard-intro {
		display: grid;
		gap: 12px;
		padding: clamp(24px, 5vw, 52px);
	}

	.dashboard-intro .display-serif {
		max-width: 17ch;
	}

	.summary-grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 16px;
		margin-top: 20px;
	}

	.summary-grid .panel {
		display: grid;
		align-content: start;
		gap: 12px;
	}

	@media (max-width: 680px) {
		.summary-grid {
			grid-template-columns: minmax(0, 1fr);
		}
	}
</style>
