<script lang="ts">
	import type { ChatMessage } from '$lib/types';

	export let message: ChatMessage;

	const formatRelative = (timestamp: string) => {
		const delta = Date.now() - new Date(timestamp).getTime();
		if (delta < 1000 * 60) {
			return 'just now';
		}
		if (delta < 1000 * 60 * 60) {
			const mins = Math.floor(delta / (1000 * 60));
			return `${mins} min${mins > 1 ? 's' : ''} ago`;
		}
		const hours = Math.floor(delta / (1000 * 60 * 60));
		return `${hours}h ago`;
	};

	const label = message.role === 'user' ? 'You' : 'Axis One';
	const initials = message.role === 'user' ? 'YOU' : 'AO';
</script>

<article class={`message ${message.role}`}>
	<div class="avatar" aria-hidden="true">{initials}</div>
	<div class="bubble">
		<div class="meta">
			<strong>{label}</strong>
			<span>• {formatRelative(message.timestamp)}</span>
			{#if message.status === 'streaming'}
				<span class="chip info">streaming</span>
			{/if}
		</div>
		<p>{message.content}</p>
	</div>
</article>
