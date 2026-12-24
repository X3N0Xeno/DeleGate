<script lang="ts">
	import { dismissToast, toastState } from '#lib/stores/toasts.svelte';
</script>

<div class="toast-region" aria-label="Notifications" aria-live="polite">
	{#each toastState.items as toast (toast.id)}
		<button class="toast" data-tone={toast.tone} onclick={() => dismissToast(toast.id)}>
			{toast.message}
		</button>
	{/each}
</div>
