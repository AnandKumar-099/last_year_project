Write-Output "Verifying Services..."
try {
    $be = Invoke-WebRequest -Uri "http://localhost:5000/health" -UseBasicParsing -TimeoutSec 5
    Write-Output "Backend (5000): OK - $($be.StatusCode)"
} catch {
    Write-Output "Backend (5000): FAILED - $_"
}

try {
    $fe = Invoke-WebRequest -Uri "http://localhost:3000" -UseBasicParsing -TimeoutSec 5
    Write-Output "Frontend (3000): OK - $($fe.StatusCode)"
} catch {
    Write-Output "Frontend (3000): FAILED - $_"
}

try {
    $ml = Invoke-WebRequest -Uri "http://localhost:8000/health" -UseBasicParsing -TimeoutSec 5
    Write-Output "ML (8000): OK - $($ml.StatusCode)"
} catch {
    Write-Output "ML (8000): FAILED - $_"
}
