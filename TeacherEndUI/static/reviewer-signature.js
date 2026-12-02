(() => {
    const canvas = document.getElementById('teacherSignatureCanvas');
    if (!canvas) return;
    const context = canvas.getContext('2d');
    let drawing = false;
    let ink = false;
    let previous;

    function point(event) {
        const bounds = canvas.getBoundingClientRect();
        return {
            x: (event.clientX - bounds.left) * canvas.width / bounds.width,
            y: (event.clientY - bounds.top) * canvas.height / bounds.height
        };
    }

    canvas.addEventListener('pointerdown', event => {
        if (event.button !== 0) return;
        event.preventDefault();
        canvas.setPointerCapture(event.pointerId);
        drawing = true;
        previous = point(event);
    });
    canvas.addEventListener('pointermove', event => {
        if (!drawing) return;
        const current = point(event);
        context.lineWidth = 4;
        context.lineCap = 'round';
        context.strokeStyle = '#172b45';
        context.beginPath();
        context.moveTo(previous.x, previous.y);
        context.lineTo(current.x, current.y);
        context.stroke();
        previous = current;
        ink = true;
    });
    canvas.addEventListener('pointerup', () => { drawing = false; });
    canvas.addEventListener('pointercancel', () => { drawing = false; });
    document.getElementById('clearTeacherSignature').onclick = () => {
        context.clearRect(0, 0, canvas.width, canvas.height);
        ink = false;
        document.getElementById('teacherSignature').value = '';
    };
    document.getElementById('reviewForm').addEventListener('submit', event => {
        if (event.submitter?.value !== 'accepted') return;
        if (!ink) {
            event.preventDefault();
            document.getElementById('signatureStatus').textContent = 'Draw your signature before approving this request.';
            canvas.scrollIntoView({ block: 'center', behavior: 'smooth' });
            return;
        }
        document.getElementById('teacherSignature').value = canvas.toDataURL('image/png');
    });
})();
