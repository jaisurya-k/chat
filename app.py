from flask import Flask, render_template, request, jsonify
import google.generativeai as genai
import re
import json
from datetime import datetime
import os

app = Flask(__name__)

# Configure Gemini API - Using API key directly in code
GEMINI_API_KEY = "AIzaSyCag5EzS7AHwfoOwaNhCMP_dmb6SIQjvWQ"  # Your actual API key
genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-2.5-flash')

# Intent patterns for classification
INTENT_PATTERNS = {
    'greeting': r'\b(hi|hello|hey|greetings|good morning|good evening|sup|wassup|yo)\b',
    'goodbye': r'\b(bye|goodbye|see you|take care|catch you later|farewell|later)\b',
    'help': r'\b(help|assist|support|guide|need help)\b',
    'about': r'\b(about|who are you|what are you|tell me about yourself)\b',
    'contact': r'\b(contact|email|phone|reach|get in touch)\b',
    'pricing': r'\b(price|cost|pricing|how much|payment|subscription|plan)\b',
    'product': r'\b(product|service|feature|what do you offer|capabilities)\b',
    'faq': r'\b(question|faq|frequently asked)\b',
    'time': r'\b(time|date|day|when|what time|today)\b',
    'weather': r'\b(weather|temperature|climate|forecast)\b',
    'thanks': r'\b(thanks|thank you|thx|appreciate|grateful)\b',
}

# Entity patterns for recognition
ENTITY_PATTERNS = {
    'email': r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b',
    'phone': r'\b(\+\d{1,3}[-.]?)?\(?\d{3}\)?[-.]?\d{3}[-.]?\d{4}\b',
    'date': r'\b(\d{1,2}[-/]\d{1,2}[-/]\d{2,4})\b',
    'number': r'\b\d+\b',
    'url': r'https?://[^\s]+',
}

# Enhanced FAQ Database with more comprehensive responses
FAQ_DATABASE = {
    'greeting': [
        "Hello! I'm OutriX AI Assistant, powered by advanced artificial intelligence. I'm here to help you with any questions you might have. What would you like to know?",
        "Hi there! Welcome to OutriX AI. I can assist you with product information, pricing, technical questions, or just have a friendly conversation. How can I help you today?",
        "Hey! Great to see you here. I'm an intelligent AI assistant ready to help with anything you need. What's on your mind?"
    ],
    'goodbye': [
        "Goodbye! It was great chatting with you. Feel free to return anytime you need assistance. Have a wonderful day!",
        "See you later! Thanks for using OutriX AI. We're here 24/7 whenever you need help. Take care!",
        "Farewell! Don't hesitate to come back if you have more questions. Have an amazing day ahead!"
    ],
    'about': [
        "I'm OutriX AI Assistant, an advanced conversational AI powered by cutting-edge natural language processing and deep learning technologies. I'm designed to understand context, remember our conversation, and provide helpful, accurate responses. I can assist with questions about our products, provide general information, solve problems, and engage in meaningful conversations. Think of me as your intelligent digital assistant, always ready to help!"
    ],
    'contact': [
        "You can reach the OutriX team through multiple channels:\n\n📧 Email: support@outrix.com\n📞 Phone: +1-800-OUTRIX (668-7494)\n💬 Live Chat: Available on our website 24/7\n🌐 Website: www.outrix.com\n📍 Office: 123 AI Innovation Drive, Tech Valley, CA 94000\n\nOur support team typically responds within 2-4 hours during business hours. For urgent matters, please call our hotline!"
    ],
    'pricing': [
        "OutriX offers flexible pricing plans tailored to your needs:\n\n💡 Starter Plan - $29/month\n- 10,000 API calls/month\n- Basic NLP features\n- Email support\n- Perfect for small projects\n\n🚀 Professional Plan - $79/month\n- 100,000 API calls/month\n- Advanced AI features\n- Priority support\n- Custom integrations\n\n🏢 Enterprise Plan - Custom Pricing\n- Unlimited API calls\n- Dedicated account manager\n- Custom AI models\n- 24/7 premium support\n- SLA guarantees\n\nWould you like more details about any specific plan or want to discuss a custom solution?"
    ],
    'product': [
        "OutriX provides comprehensive AI solutions for modern businesses:\n\n🤖 AI Chatbots\n- Intelligent customer service automation\n- Multi-language support\n- Custom personality and branding\n\n🧠 NLP Services\n- Sentiment analysis\n- Text classification\n- Entity recognition\n- Language translation\n\n⚡ Custom ML Models\n- Tailored to your specific needs\n- Industry-specific solutions\n- Continuous learning and improvement\n\n📊 Data Analytics\n- Real-time insights\n- Predictive analytics\n- Visual dashboards\n\n🔌 Easy Integration\n- RESTful APIs\n- SDKs for popular languages\n- Comprehensive documentation\n\nWhat specific solution interests you? I'd be happy to provide more detailed information!"
    ],
    'help': [
        "I'm here to help you with a wide range of topics! Here's what I can assist you with:\n\n💼 Business Inquiries\n- Product information and features\n- Pricing and subscription plans\n- Custom solutions for your business\n\n🛠️ Technical Support\n- API integration questions\n- Troubleshooting issues\n- Best practices and recommendations\n\n📚 General Information\n- How our AI works\n- Use cases and examples\n- Getting started guides\n\n💬 Conversation\n- Answer general knowledge questions\n- Provide explanations and insights\n- Engage in friendly discussion\n\nWhat specific topic would you like help with? Feel free to ask me anything!"
    ],
    'time': [
        f"The current date and time is: {datetime.now().strftime('%A, %B %d, %Y at %I:%M:%S %p')}\n\nIs there anything else you'd like to know about dates, times, or scheduling?"
    ],
    'thanks': [
        "You're very welcome! I'm glad I could help. Is there anything else you'd like to know?",
        "My pleasure! That's what I'm here for. Feel free to ask if you have more questions!",
        "Happy to help! Don't hesitate to reach out if you need anything else."
    ],
    'weather': [
        "I don't have real-time weather data access at the moment, but I can suggest some great weather resources:\n\n- Weather.com\n- AccuWeather\n- Weather apps on your smartphone\n\nFor the most accurate local forecast, I recommend checking these sources. Is there anything else I can help you with?"
    ]
}

# Conversation history (in production, use session management or database)
conversation_history = []


def classify_intent(text):
    """Classify user intent using pattern matching"""
    text_lower = text.lower()
    for intent, pattern in INTENT_PATTERNS.items():
        if re.search(pattern, text_lower):
            return intent
    return 'general'


def extract_entities(text):
    """Extract entities from text"""
    entities = {}
    for entity_type, pattern in ENTITY_PATTERNS.items():
        matches = re.findall(pattern, text)
        if matches:
            entities[entity_type] = matches
    return entities


def get_faq_response(intent):
    """Get response from FAQ database"""
    if intent in FAQ_DATABASE:
        import random
        return random.choice(FAQ_DATABASE[intent])
    return None


def clean_markdown(text):
    """Remove markdown formatting like ** and other symbols"""
    # Remove bold markers
    text = re.sub(r'\*\*([^\*]+)\*\*', r'\1', text)
    # Remove italic markers
    text = re.sub(r'\*([^\*]+)\*', r'\1', text)
    # Remove code blocks
    text = re.sub(r'```[^\n]*\n', '', text)
    text = re.sub(r'```', '', text)
    # Remove inline code
    text = re.sub(r'`([^`]+)`', r'\1', text)
    # Remove headers
    text = re.sub(r'#{1,6}\s+', '', text)
    # Clean up extra whitespace
    text = re.sub(r'\n{3,}', '\n\n', text)

    return text.strip()


def generate_gemini_response(user_message, intent, entities):
    """Generate comprehensive response using Gemini API with enhanced context"""

    # Get conversation context
    context = ""
    if conversation_history:
        recent_history = conversation_history[-5:]  # Last 5 exchanges
        context = "\n".join([f"User: {h['user']}\nAssistant: {h['bot']}" for h in recent_history])

    # Build enhanced context-aware prompt
    prompt = f"""You are OutriX AI Assistant, an advanced, intelligent, and helpful AI chatbot. You are knowledgeable, professional, friendly, and conversational.

CONVERSATION CONTEXT:
{context if context else 'This is the start of the conversation.'}

CURRENT USER INPUT:
Message: {user_message}
Detected Intent: {intent}
Detected Entities: {json.dumps(entities) if entities else 'None'}

YOUR ROLE AND CAPABILITIES:
- You are an expert AI assistant with broad knowledge across many topics
- You can answer questions about technology, science, business, general knowledge, and more
- You provide detailed, accurate, and helpful responses
- You maintain context throughout the conversation
- You are professional yet friendly and approachable

RESPONSE GUIDELINES:
important give 2 or 3 lines of response only not give hour lines of answers
1. Provide comprehensive, detailed answers that fully address the user's question
2. If the question is simple, give a clear direct answer followed by relevant context
3. If the question is complex, break down your response into clear sections
4. Use natural language WITHOUT any markdown formatting (no **, #, -, or special symbols)
5. Be conversational and engaging while remaining professional
6. If you don't have specific information, provide helpful alternatives or suggestions
7. For general questions, provide thorough explanations with examples when helpful
8. Keep responses well-structured but in plain text format
9. Remember previous context and reference it when relevant
10. If the user asks about OutriX products/services, mention that I can provide details

IMPORTANT:
- Write in plain text with natural line breaks for readability
- NO markdown formatting of any kind
- Be thorough and informative
- Aim for 100-250 words for most responses (longer for complex topics)
- Always be helpful and never refuse to answer general knowledge questions

Now, provide a helpful, comprehensive response to the user's message:"""

    try:
        response = model.generate_content(prompt)
        # Clean any markdown formatting from response
        cleaned_response = clean_markdown(response.text)

        # Ensure response is substantial
        if len(cleaned_response) < 50:
            # If response is too short, try again with emphasis on detail
            follow_up_prompt = f"{prompt}\n\nProvide a more detailed and comprehensive response with examples and context."
            response = model.generate_content(follow_up_prompt)
            cleaned_response = clean_markdown(response.text)

        return cleaned_response
    except Exception as e:
        print(f"Error generating response: {str(e)}")
        return "I apologize, but I'm experiencing a technical issue at the moment. I'm still here to help though! Could you please rephrase your question, or ask me something else?"


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/chat', methods=['POST'])
def chat():
    try:
        data = request.json
        user_message = data.get('message', '').strip()

        if not user_message:
            return jsonify({'error': 'No message provided'}), 400

        # Step 1: Intent Classification
        intent = classify_intent(user_message)

        # Step 2: Entity Recognition
        entities = extract_entities(user_message)

        # Step 3: Response Generation Strategy
        # Use FAQ for specific intents (greeting, goodbye, thanks, contact, pricing, product)
        # Use Gemini for everything else to provide comprehensive responses

        if intent in ['greeting', 'goodbye', 'thanks', 'contact', 'pricing', 'product', 'about', 'help', 'time']:
            # Get FAQ response for these specific intents
            bot_response = get_faq_response(intent)
        else:
            # Use Gemini API for all other queries (general questions, complex queries, etc.)
            bot_response = generate_gemini_response(user_message, intent, entities)

        # Update conversation history
        conversation_history.append({
            'user': user_message,
            'bot': bot_response,
            'intent': intent,
            'entities': entities,
            'timestamp': datetime.now().isoformat()
        })

        # Keep only last 20 conversations for better context
        if len(conversation_history) > 20:
            conversation_history.pop(0)

        return jsonify({
            'response': bot_response,
            'intent': intent,
            'entities': entities,
            'timestamp': datetime.now().isoformat()
        })

    except Exception as e:
        print(f"Error in chat endpoint: {str(e)}")
        return jsonify({
            'response': "I apologize for the inconvenience. I'm experiencing a technical issue. Please try again, and if the problem persists, contact our support team.",
            'intent': 'error',
            'entities': {},
            'error': str(e)
        }), 500


@app.route('/clear', methods=['POST'])
def clear_history():
    """Clear conversation history"""
    global conversation_history
    conversation_history = []
    return jsonify({'message': 'Conversation cleared successfully'})


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'conversations_in_memory': len(conversation_history)
    })


if __name__ == '__main__':
    port = int(os.environ.get("PORT", 5000))
    print(f"🚀 OutriX AI Chatbot Server Starting...")
    print(f"📡 Server running on port {port}")
    print("✅ Ready to accept requests!")
    app.run(host='0.0.0.0', port=port)