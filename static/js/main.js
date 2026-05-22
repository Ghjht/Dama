document.addEventListener('DOMContentLoaded', function() {
    var flashes = document.querySelectorAll('.flash');
    flashes.forEach(function(f) {
        setTimeout(function() {
            f.style.opacity = '0';
            f.style.transition = 'opacity 0.5s';
            setTimeout(function() { f.remove(); }, 500);
        }, 4000);
    });
});
