<script lang="ts">
	import type { Snippet } from 'svelte';
	import Modal from './Modal.svelte';

	interface Props {
		title: string;
		description: string;
		confirmLabel?: string;
		tone?: 'danger' | 'normal';
		onClose: () => void;
		onConfirm: () => void | Promise<void>;
		children?: Snippet;
	}

	let {
		title,
		description,
		confirmLabel = 'Confirm',
		tone = 'normal',
		onClose,
		onConfirm,
		children
	}: Props = $props();
	let busy = $state(false);

	async function confirm(): Promise<void> {
		busy = true;
		try {
			await onConfirm();
		} finally {
			busy = false;
		}
	}
</script>

<Modal {title} {description} {onClose}>
	<div class="confirm-body">
		{#if children}{@render children()}{/if}
		<div class="actions">
			<button class="button button-quiet" type="button" disabled={busy} onclick={onClose}>Cancel</button>
			<button
				class={tone === 'danger' ? 'button danger' : 'button'}
				type="button"
				disabled={busy}
				onclick={confirm}
			>
				{busy ? 'Working…' : confirmLabel}
			</button>
		</div>
	</div>
</Modal>

<style>
	.confirm-body {
		display: grid;
		gap: 20px;
	}

	.actions {
		display: flex;
		justify-content: end;
		gap: 9px;
	}

	.danger {
		background: var(--danger);
	}
</style>
