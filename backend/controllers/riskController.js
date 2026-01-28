import Order from '../models/Order.js';
import User from '../models/User.js';
import { asyncHandler } from '../middleware/errorHandler.js';
import fetch from 'node-fetch'; // Ensure node-fetch is available or use global fetch in Node 18+

const ML_URL = 'http://localhost:8000';

/**
 * @desc    Analyze risk for a specific agreement (order)
 * @route   POST /api/orders/:id/analyze-risk
 * @access  Private (Buyer or Farmer)
 */
export const analyzeOrderRisk = asyncHandler(async (req, res) => {
    const order = await Order.findById(req.params.id)
        .populate('buyerId')
        .populate('farmerId')
        .populate('cropId');

    if (!order) {
        return res.status(404).json({
            success: false,
            message: 'Order not found',
        });
    }

    // Check authorization
    const isInvolved =
        order.buyerId._id.toString() === req.user._id.toString() ||
        order.farmerId._id.toString() === req.user._id.toString();

    if (!isInvolved && req.user.role !== 'admin') {
        return res.status(403).json({
            success: false,
            message: 'Not authorized to analyze this order',
        });
    }

    // Prepare data for ML Model
    const payload = {
        crop: order.cropId.name,
        quantity: order.quantity,
        amount: order.totalPrice,
        past_defaults: order.buyerId.pastDefaults || 0,
        weather_risk: 0.5, // Todo: Integration with Weather API
        reliability: order.farmerId.reliabilityScore || 4.5
    };

    try {
        const response = await fetch(`${ML_URL}/predict-risk`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (!response.ok) {
            throw new Error(`ML Service Error: ${response.statusText}`);
        }

        const data = await response.json();

        // Save to DB
        order.riskScore = data.risk_score;
        order.riskLevel = data.risk_level;
        await order.save();

        res.json({
            success: true,
            data: {
                riskScore: data.risk_score,
                riskLevel: data.risk_level,
                details: payload
            }
        });

    } catch (error) {
        console.error('Risk Analysis Failed:', error);
        return res.status(500).json({
            success: false,
            message: 'Risk analysis service unavailable',
            error: error.message
        });
    }
});
