<script lang="ts">
	import { page } from '$app/state';
	import { onMount } from 'svelte';

	let isRegister = $derived(page.url.pathname === '/register');
	let loginGateState = $state('locked');

	onMount(() => {
		if (isRegister) return;
		const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
		const timeout = window.setTimeout(() => {
			loginGateState = 'active';
		}, reduceMotion ? 0 : 900);
		return () => window.clearTimeout(timeout);
	});
</script>

<section class="auth-aside" aria-label="About DeleGate">
	<a class="brand" href="/login">
		<svg class="ico" aria-hidden="true"><use href="#i-mark" /></svg>
		DeleGate
	</a>

	<div class="auth-statement">
		{#if isRegister}
			<h2>One task at a time, on purpose.</h2>
			<p>
				Mine a task, work it, hand it in for review. Your manager decides when it's done and when the
				next gate opens.
			</p>
		{:else}
			<h2>Work moves through gates.</h2>
			<p>Managers open each gate once the one before it is done. Claimants mine what's inside.</p>
		{/if}
	</div>

	{#if isRegister}
		<ol class="gates" aria-hidden="true">
			<li class="gate" data-state="active" style="--fill: 66">
				<div class="gate-rail"><span class="gate-rail-fill"></span></div>
				<div class="gate-head">
					<span class="gate-no">G1</span>
					<svg class="lock" viewBox="0 0 24 24">
						<path class="lock-shackle" d="M8 11V8a4 4 0 0 1 8 0v3" />
						<rect class="lock-body" x="5" y="11" width="14" height="9" rx="2" />
						<path class="lock-check" d="M9 15.5l2.2 2.2 3.8-4" />
					</svg>
				</div>
				<h3 class="gate-name">Your first gate</h3>
				<p class="gate-count mono">2/3 done</p>
			</li>
			<li class="gate" data-state="locked" style="--fill: 0">
				<div class="gate-rail"><span class="gate-rail-fill"></span></div>
				<div class="gate-head">
					<span class="gate-no">G2</span>
					<svg class="lock" viewBox="0 0 24 24">
						<path class="lock-shackle" d="M8 11V8a4 4 0 0 1 8 0v3" />
						<rect class="lock-body" x="5" y="11" width="14" height="9" rx="2" />
						<path class="lock-check" d="M9 15.5l2.2 2.2 3.8-4" />
					</svg>
				</div>
				<h3 class="gate-name">Waiting on G1</h3>
				<p class="gate-count mono">0/4 done</p>
			</li>
		</ol>
	{:else}
		<ol class="gates" aria-hidden="true">
			<li class="gate" data-state="passed" style="--fill: 100">
				<div class="gate-rail"><span class="gate-rail-fill"></span></div>
				<div class="gate-head">
					<span class="gate-no">G1</span>
					<svg class="lock" viewBox="0 0 24 24">
						<path class="lock-shackle" d="M8 11V8a4 4 0 0 1 8 0v3" />
						<rect class="lock-body" x="5" y="11" width="14" height="9" rx="2" />
						<path class="lock-check" d="M9 15.5l2.2 2.2 3.8-4" />
					</svg>
				</div>
				<h3 class="gate-name">Discovery</h3>
				<p class="gate-count mono">3/3 done</p>
			</li>
			<li class="gate" data-state={loginGateState} data-then="active" style="--fill: 0">
				<div class="gate-rail"><span class="gate-rail-fill"></span></div>
				<div class="gate-head">
					<span class="gate-no">G2</span>
					<svg class="lock" viewBox="0 0 24 24">
						<path class="lock-shackle" d="M8 11V8a4 4 0 0 1 8 0v3" />
						<rect class="lock-body" x="5" y="11" width="14" height="9" rx="2" />
						<path class="lock-check" d="M9 15.5l2.2 2.2 3.8-4" />
					</svg>
				</div>
				<h3 class="gate-name">Engine</h3>
				<p class="gate-count mono">0/5 done</p>
			</li>
			<li class="gate" data-state="locked" style="--fill: 0">
				<div class="gate-rail"><span class="gate-rail-fill"></span></div>
				<div class="gate-head">
					<span class="gate-no">G3</span>
					<svg class="lock" viewBox="0 0 24 24">
						<path class="lock-shackle" d="M8 11V8a4 4 0 0 1 8 0v3" />
						<rect class="lock-body" x="5" y="11" width="14" height="9" rx="2" />
						<path class="lock-check" d="M9 15.5l2.2 2.2 3.8-4" />
					</svg>
				</div>
				<h3 class="gate-name">Launch</h3>
				<p class="gate-count mono">0/4 done</p>
			</li>
		</ol>
	{/if}
</section>
