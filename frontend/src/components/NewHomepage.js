import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import axios from 'axios';
import { 
  ArrowRight, 
  CheckCircle, 
  Users, 
  Zap, 
  Clock, 
  DollarSign, 
  Star, 
  Play,
  ChevronDown,
  Smartphone,
  Mail,
  MessageSquare,
  Target,
  BarChart3,
  Shield,
  Globe,
  Calendar,
  Bell,
  Crown,
  ArrowUp,
  ArrowDown,
  Minus,
  X,
  ExternalLink,
  Heart,
  Briefcase,
  Info,
  Menu,
  Building,
  GraduationCap,
  Home,
  Wrench
} from 'lucide-react';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;

// Create axios instance
const api = axios.create({
  baseURL: BACKEND_URL,
  withCredentials: true,
});

// Date formatting utility function
const formatDate = (dateString, options = {}) => {
  if (!dateString) return '';
  
  try {
    const date = new Date(dateString);
    if (isNaN(date.getTime())) return dateString; // Return original if invalid
    
    // Use default format
    const format = options.format || 'DD MMM YYYY';
    
    // Handle different date formats
    switch (format) {
      case 'DD MMM YYYY':
        return new Intl.DateTimeFormat('en-US', {
          day: '2-digit',
          month: 'short',
          year: 'numeric',
          timeZone: options.timezone || 'UTC'
        }).format(date);
      
      default:
        return date.toLocaleDateString();
    }
  } catch (error) {
    console.error('Error formatting date:', error);
    return dateString;
  }
};

// FAQ Item Component
const FAQItem = ({ question, answer }) => {
  const [isOpen, setIsOpen] = useState(false);

  return (
    <div className="border border-gray-200 rounded-lg">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="w-full px-6 py-4 text-left flex justify-between items-center hover:bg-gray-50 transition-colors"
      >
        <span className="font-semibold text-gray-900">{question}</span>
        <ChevronDown className={`w-5 h-5 text-gray-500 transition-transform duration-200 ${isOpen ? 'rotate-180' : ''}`} />
      </button>
      {isOpen && (
        <div className="px-6 pb-4">
          <p className="text-gray-600 leading-relaxed">{answer}</p>
        </div>
      )}
    </div>
  );
};

const NewHomepage = () => {
  const navigate = useNavigate();
  
  // State for header scroll effect
  const [isScrolled, setIsScrolled] = useState(false);
  const [teamMembers, setTeamMembers] = useState(10);
  const [workspaces, setWorkspaces] = useState(1);
  const [billingCycle, setBillingCycle] = useState('monthly');
  const [selectedPlan, setSelectedPlan] = useState('pro');
  const [isVisible, setIsVisible] = useState({});
  const [logoUrl, setLogoUrl] = useState('');
  const [featureImages, setFeatureImages] = useState([]);
  const [featuredBlog, setFeaturedBlog] = useState(null);
  const [planConfigurations, setPlanConfigurations] = useState([]);
  const [showLoginModal, setShowLoginModal] = useState(false);
  const [isLoggedIn, setIsLoggedIn] = useState(false);
  const [loginMethod, setLoginMethod] = useState('google');
  const [mobileNumber, setMobileNumber] = useState('');
  const [otp, setOtp] = useState('');
  const [otpSent, setOtpSent] = useState(false);
  const [otpLoading, setOtpLoading] = useState(false);
  const [googleClientId, setGoogleClientId] = useState('');
  const [currentTickerIndex, setCurrentTickerIndex] = useState(0);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  // Social proof ticker messages
  const socialProofTickers = [
    { name: "Sarah from Austin", action: "just automated her team's follow-ups" },
    { name: "Michael from Seattle", action: "reduced missed deadlines by 80%" },
    { name: "Jessica from NYC", action: "streamlined her restaurant operations" },
    { name: "David from Chicago", action: "automated client check-ins" },
    { name: "Rachel from Miami", action: "organized her family's schedules" },
    { name: "James from Denver", action: "eliminated forgotten tasks" },
    { name: "Lisa from Boston", action: "boosted team productivity by 40%" },
    { name: "Kevin from Phoenix", action: "never misses important follow-ups anymore" }
  ];

  // SEO and performance optimizations
  useEffect(() => {
    // Set document title and meta tags
    document.title = "TaskChime – Follow-Up Automation & Task Management | Per-Workspace Pricing";
    
    // Update meta description
    let metaDescription = document.querySelector('meta[name="description"]');
    if (!metaDescription) {
      metaDescription = document.createElement('meta');
      metaDescription.setAttribute('name', 'description');
      document.head.appendChild(metaDescription);
    }
    metaDescription.setAttribute('content', `Automate follow-ups via Email/SMS/WhatsApp. Pay per workspace—not per user. Pro $${getPlanDetails('PRO').monthly_price / 100}/workspace, Premium $${getPlanDetails('PREMIUM').monthly_price / 100} flat. Start free.`);
    
    // Add schema markup for Product and Organization
    const schema = {
      "@context": "https://schema.org",
      "@graph": [
        {
          "@type": "Product",
          "name": "TaskChime",
          "description": "Follow-up automation and task management platform with per-workspace pricing",
          "brand": {
            "@type": "Brand",
            "name": "TaskChime"
          },
          "offers": [
            {
              "@type": "Offer",
              "name": "Free Plan",
              "price": "0",
              "priceCurrency": "USD"
            },
            {
              "@type": "Offer", 
              "name": "Pro Plan",
              "price": "20",
              "priceCurrency": "USD",
              "billingIncrement": "P1M"
            },
            {
              "@type": "Offer",
              "name": "Premium Plan", 
              "price": "50",
              "priceCurrency": "USD",
              "billingIncrement": "P1M"
            }
          ]
        },
        {
          "@type": "Organization",
          "@id": "https://taskchime.com/#organization",
          "name": "TaskChime",
          "url": "https://taskchime.com",
          "description": "Professional follow-up automation for everyone"
        },
        {
          "@type": "FAQPage",
          "mainEntity": [
            {
              "@type": "Question",
              "name": "What is TaskChime?",
              "acceptedAnswer": {
                "@type": "Answer", 
                "text": "TaskChime is an AI-powered task and follow-up reminder app designed for individuals, teams, and small businesses."
              }
            },
            {
              "@type": "Question",
              "name": "How is TaskChime different from Asana or Trello?",
              "acceptedAnswer": {
                "@type": "Answer",
                "text": "Unlike Asana or Trello which charge per user, TaskChime charges per workspace (Pro) or offers a flat rate (Premium)."
              }
            }
          ]
        }
      ]
    };
    
    let schemaScript = document.querySelector('script[type="application/ld+json"]');
    if (!schemaScript) {
      schemaScript = document.createElement('script');
      schemaScript.type = 'application/ld+json';
      document.head.appendChild(schemaScript);
    }
    schemaScript.textContent = JSON.stringify(schema);
    
    // Preconnect to font providers for performance
    const preconnectLinks = [
      'https://fonts.googleapis.com',
      'https://fonts.gstatic.com'
    ];
    
    preconnectLinks.forEach(href => {
      if (!document.querySelector(`link[href="${href}"]`)) {
        const link = document.createElement('link');
        link.rel = 'preconnect';
        link.href = href;
        if (href.includes('gstatic')) link.crossOrigin = 'anonymous';
        document.head.appendChild(link);
      }
    });
  }, []);

  // Load data on component mount
  useEffect(() => {
    // Check if user is logged in
    const user = localStorage.getItem('user');
    setIsLoggedIn(!!user);
    
    // Load logo from admin dashboard
    loadLogo();
    
    // Load feature images
    loadFeatureImages();
    
    // Load featured blog
    loadFeaturedBlog();
    
    // Load plan configurations for dynamic pricing
    loadPlanConfigurations();
  }, []);

  // Social proof ticker rotation effect
  useEffect(() => {
    const interval = setInterval(() => {
      setCurrentTickerIndex((prevIndex) => 
        (prevIndex + 1) % socialProofTickers.length
      );
    }, 4000); // Change every 4 seconds

    return () => clearInterval(interval);
  }, [socialProofTickers.length]);

  // Handle scroll effect for header
  useEffect(() => {
    const handleScroll = () => {
      const scrollTop = window.scrollY;
      setIsScrolled(scrollTop > 10);
    };

    window.addEventListener('scroll', handleScroll);
    return () => window.removeEventListener('scroll', handleScroll);
  }, []);

  const loadLogo = async () => {
    try {
      const response = await api.get('/api/public/auth-config');
      const logoUrl = response.data?.logo_url;
      const googleClientId = response.data?.google_client_id;
      
      if (logoUrl) {
        const absoluteLogoUrl = logoUrl.startsWith('http') ? logoUrl : `${BACKEND_URL}${logoUrl}`;
        setLogoUrl(absoluteLogoUrl);
      }
      if (googleClientId) {
        setGoogleClientId(googleClientId);
      }
    } catch (error) {
      console.log('Logo not loaded:', error.message);
    }
  };

  const loadFeatureImages = async () => {
    try {
      const response = await api.get('/api/public/feature-images');
      console.log('Feature images response:', response.data);
      setFeatureImages(response.data);
    } catch (error) {
      console.log('Feature images not loaded:', error.message);
    }
  };

  const loadFeaturedBlog = async () => {
    try {
      const response = await api.get('/api/blog/featured');
      console.log('Featured blog response:', response.data);
      setFeaturedBlog(response.data);
    } catch (error) {
      console.log('Featured blog not loaded:', error.message);
      setFeaturedBlog(null);
    }
  };

  const loadPlanConfigurations = async () => {
    try {
      const response = await api.get('/api/plan-configurations');
      console.log('Plan configurations response:', response.data);
      setPlanConfigurations(response.data);
    } catch (error) {
      console.error('Failed to load plan configurations:', error);
    }
  };

  // Helper function to get plan details from dynamic config
  const getPlanDetails = (planName) => {
    const planConfig = planConfigurations.find(p => 
      p.plan_name === planName.toUpperCase() || 
      p.display_name === planName
    );
    
    // Fallback values if plan not found in config
    const fallbacks = {
      'FREE': { max_members: 5, max_workspaces: 2, max_tasks_per_workspace: 3, monthly_price: 0 },
      'PRO': { max_members: 10, max_workspaces: -1, max_tasks_per_workspace: -1, monthly_price: 2000 },
      'PREMIUM': { max_members: -1, max_workspaces: -1, max_tasks_per_workspace: -1, monthly_price: 5000 }
    };
    
    return planConfig || fallbacks[planName.toUpperCase()] || fallbacks['FREE'];
  };

  // Intersection Observer for animations
  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          setIsVisible(prev => ({
            ...prev,
            [entry.target.id]: entry.isIntersecting
          }));
        });
      },
      { threshold: 0.1 }
    );

    const elements = document.querySelectorAll('[id^="animate-"]');
    elements.forEach((el) => observer.observe(el));

    return () => observer.disconnect();
  }, []);

  // Pricing calculations with dynamic data
  const calculateCompetitorCosts = (members) => {
    return {
      asana: Math.round(members * (billingCycle === 'monthly' ? 13.49 : 10.99)),
      trello: Math.round(members * (billingCycle === 'monthly' ? 12.50 : 10)),
      clickup: Math.round(members * (billingCycle === 'monthly' ? 10 : 7)),
      monday: Math.round(Math.max(3, members) * (billingCycle === 'monthly' ? 14 : 12))
    };
  };

  // Auto-scale workspace logic based on member limits
  const handleTeamMembersChange = (newTeamMembers) => {
    setTeamMembers(newTeamMembers);
    
    // Only apply logic for Pro plan (Premium has unlimited members per workspace)
    if (selectedPlan === 'pro') {
      const proConfig = getPlanDetails('PRO');
      const maxMembersPerWorkspace = proConfig.max_members || 10; // fallback to 10
      
      // Calculate required workspaces based on member limits
      const requiredWorkspaces = Math.ceil(newTeamMembers / maxMembersPerWorkspace);
      
      // Auto-update workspaces if needed
      if (requiredWorkspaces > workspaces) {
        setWorkspaces(requiredWorkspaces);
      }
    }
  };

  // Calculate the actual member limits dynamically
  const getMaxTeamMembers = () => {
    if (selectedPlan === 'premium') {
      return 100; // Premium can have up to 100 members (reasonable UI limit)
    }
    
    const proConfig = getPlanDetails('PRO');
    const maxMembersPerWorkspace = proConfig.max_members || 10;
    const maxWorkspaces = 10; // UI limit for workspaces slider
    
    return maxMembersPerWorkspace * maxWorkspaces; // e.g., 10 members * 10 workspaces = 100 max
  };

  const calculateTaskChimeCosts = () => {
    const proConfig = getPlanDetails('PRO');
    const premiumConfig = getPlanDetails('PREMIUM');
    
    // Annual discount: 2 months free = 10/12 of annual cost
    const proPrice = billingCycle === 'monthly' 
      ? (proConfig.monthly_price / 100) 
      : Math.round(proConfig.monthly_price * 10 / 12 / 100 * 100) / 100; // Round to 2 decimal places
    const premiumPrice = billingCycle === 'monthly' 
      ? (premiumConfig.monthly_price / 100) 
      : Math.round(premiumConfig.monthly_price * 10 / 12 / 100 * 100) / 100; // Round to 2 decimal places
    
    if (selectedPlan === 'pro') {
      return workspaces * proPrice;
    } else {
      return premiumPrice; // Flat rate regardless of workspaces/members
    }
  };

  const competitorCosts = calculateCompetitorCosts(teamMembers);
  const taskChimeCost = calculateTaskChimeCosts();
  const savings = Math.max(...Object.values(competitorCosts)) - taskChimeCost;

  const scrollToSection = (sectionId) => {
    document.getElementById(sectionId)?.scrollIntoView({ 
      behavior: 'smooth',
      block: 'start'
    });
  };

  const handleGoogleLogin = async () => {
    if (googleClientId) {
      const redirectUri = encodeURIComponent(`${window.location.origin}/auth/callback`);
      const scope = encodeURIComponent('openid email profile');
      const googleAuthUrl = `https://accounts.google.com/o/oauth2/v2/auth?client_id=${googleClientId}&redirect_uri=${redirectUri}&response_type=code&scope=${scope}&access_type=offline`;
      window.location.href = googleAuthUrl;
    } else {
      console.error('Google OAuth not configured');
    }
  };

  const handleSendOTP = async () => {
    console.log('🔍 handleSendOTP called with mobile:', mobileNumber);
    if (!mobileNumber) {
      console.error('Please enter mobile number');
      return;
    }

    // Validate mobile number - extract only digits
    const digitsOnly = mobileNumber.replace(/\D/g, '');
    
    // Special handling for test number
    if (digitsOnly === '19862019') {
      // Test number is valid - 8 digits is OK for testing
    } else {
      // Regular validation for real numbers
      if (digitsOnly.length < 10) {
        console.error('Mobile number must be at least 10 digits');
        return;
      }
      
      if (digitsOnly.length > 15) {
        console.error('Mobile number cannot exceed 15 digits');
        return;
      }
    }

    setOtpLoading(true);
    try {
      const response = await api.post('/api/auth/mobile/send-otp', {
        mobile: digitsOnly // Send clean digits only
      });
      
      setOtpSent(true);
      console.log('✅ OTP sent successfully');
      console.log('🔍 OTP sent:', response.data.otp); // Remove in production
    } catch (error) {
      console.error('Failed to send OTP:', error.response?.data?.detail || 'Failed to send OTP');
    } finally {
      setOtpLoading(false);
    }
  };

  const handleVerifyOTP = async () => {
    if (!otp) {
      console.error('Please enter OTP');
      return;
    }

    setOtpLoading(true);
    try {
      // Clean mobile number same way as send OTP
      const digitsOnly = mobileNumber.replace(/\D/g, '');
      console.log('🔍 Verifying OTP with mobile:', digitsOnly, 'OTP:', otp);
      const response = await api.post('/api/auth/mobile/verify-otp', {
        mobile: digitsOnly, // Use cleaned digits same as send OTP
        otp: otp
      });
      
      console.log('✅ OTP verification response:', response.data);
      
      // Combine user data with session token for localStorage
      const userWithSession = {
        ...response.data.user,
        session_token: response.data.session_token
      };
      
      console.log('💾 Storing user data in localStorage:', userWithSession);
      localStorage.setItem('user', JSON.stringify(userWithSession));
      // Also store session_token separately for compatibility
      localStorage.setItem('session_token', response.data.session_token);
      
      // Small delay to ensure localStorage write completes in preview environments
      await new Promise(resolve => setTimeout(resolve, 100));
      
      if (response.data.onboarding) {
        console.log('Welcome to TaskChime! Complete your referral onboarding to unlock Free Plan forever.');
        setShowLoginModal(false);
        navigate('/onboarding');
      } else {
        console.log('Login successful!');
        setShowLoginModal(false);
        navigate('/dashboard');
      }
    } catch (error) {
      console.error('❌ OTP verification error:', error);
      console.error('❌ Error response:', error.response?.data);
      console.error('❌ Error status:', error.response?.status);
      console.error('Invalid OTP:', error.response?.data?.detail || 'Invalid OTP');
    } finally {
      setOtpLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-white">
      {/* Header - Mobile Optimized with Dynamic Scroll Background */}
      <header className={`sticky top-0 z-50 transition-all duration-300 ${
        isScrolled 
          ? 'bg-white/95 backdrop-blur-sm shadow-md border-b border-gray-200' 
          : 'bg-white/90 border-b border-transparent'
      }`}>
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex justify-between items-center py-3 sm:py-4">
            {/* Logo */}
            <div className="flex items-center space-x-2">
              {logoUrl && logoUrl.trim() ? (
                <img src={logoUrl} alt="TaskChime Logo" className="w-8 h-8 sm:w-10 sm:h-10 rounded-lg object-cover" />
              ) : (
                <div className="w-8 h-8 sm:w-10 sm:h-10 bg-indigo-600 rounded-lg flex items-center justify-center">
                  <Bell className="w-4 h-4 sm:w-6 sm:h-6 text-white" />
                </div>
              )}
              <span className="text-lg sm:text-2xl font-bold bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">TaskChime</span>
            </div>

            {/* Desktop Navigation */}
            <nav className="hidden lg:flex space-x-8">
              <a href="#animate-value-props" className="text-gray-600 hover:text-indigo-600 transition-colors">Features</a>
              <a href="#animate-pricing" className="text-gray-600 hover:text-indigo-600 transition-colors">Pricing</a>
              <a href="#testimonials" className="text-gray-600 hover:text-indigo-600 transition-colors">Reviews</a>
              <a href="/blog" className="text-gray-600 hover:text-indigo-600 transition-colors">Blog</a>
            </nav>

            {/* Desktop CTA Buttons */}
            <div className="hidden md:flex items-center space-x-3">
              {isLoggedIn ? (
                <button
                  onClick={() => navigate('/dashboard')}
                  className="bg-indigo-600 hover:bg-indigo-700 text-white px-4 lg:px-6 py-2 rounded-lg font-semibold transition-colors text-sm lg:text-base"
                >
                  Dashboard
                </button>
              ) : (
                <>
                  <button
                    onClick={() => setShowLoginModal(true)}
                    className="text-gray-600 hover:text-indigo-600 transition-colors font-medium text-sm lg:text-base"
                  >
                    Sign In
                  </button>
                  <button
                    onClick={() => setShowLoginModal(true)}
                    className="bg-indigo-600 hover:bg-indigo-700 text-white px-4 lg:px-6 py-2 rounded-lg font-semibold transition-colors text-sm lg:text-base"
                  >
                    Start Free
                  </button>
                </>
              )}
            </div>

            {/* Mobile CTA Button + Menu Button */}
            <div className="flex md:hidden items-center space-x-2">
              {!isLoggedIn && (
                <button
                  onClick={() => setShowLoginModal(true)}
                  className="bg-indigo-600 hover:bg-indigo-700 text-white px-3 py-1.5 rounded-lg font-semibold transition-colors text-sm"
                >
                  Start Free
                </button>
              )}
              <button
                onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
                className="p-2 rounded-lg text-gray-600 hover:text-indigo-600 hover:bg-gray-100 transition-colors"
                aria-label="Toggle menu"
              >
                {mobileMenuOpen ? (
                  <X className="w-5 h-5" />
                ) : (
                  <Menu className="w-5 h-5" />
                )}
              </button>
            </div>
          </div>

          {/* Mobile Navigation Menu */}
          {mobileMenuOpen && (
            <div className="md:hidden border-t border-gray-200 py-4">
              <nav className="flex flex-col space-y-4">
                <a 
                  href="#animate-value-props" 
                  className="text-gray-600 hover:text-indigo-600 transition-colors font-medium"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  Features
                </a>
                <a 
                  href="#animate-pricing" 
                  className="text-gray-600 hover:text-indigo-600 transition-colors font-medium"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  Pricing
                </a>
                <a 
                  href="#testimonials" 
                  className="text-gray-600 hover:text-indigo-600 transition-colors font-medium"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  Reviews
                </a>
                <a 
                  href="/blog" 
                  className="text-gray-600 hover:text-indigo-600 transition-colors font-medium"
                  onClick={() => setMobileMenuOpen(false)}
                >
                  Blog
                </a>
                {isLoggedIn ? (
                  <button
                    onClick={() => {
                      setMobileMenuOpen(false);
                      navigate('/dashboard');
                    }}
                    className="text-left bg-indigo-600 hover:bg-indigo-700 text-white px-4 py-2 rounded-lg font-semibold transition-colors"
                  >
                    Dashboard
                  </button>
                ) : (
                  <button
                    onClick={() => {
                      setMobileMenuOpen(false);
                      setShowLoginModal(true);
                    }}
                    className="text-left text-gray-600 hover:text-indigo-600 transition-colors font-medium"
                  >
                    Sign In
                  </button>
                )}
              </nav>
            </div>
          )}
        </div>
      </header>
      {/* Hero Section */}
      <section className="relative bg-gradient-to-br from-indigo-50 via-white to-purple-50 overflow-hidden" style={{ minHeight: '75vh' }}>
        <div className="absolute inset-0 bg-grid-pattern opacity-5"></div>
        <div className="relative max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-full flex items-center">
          <div className="w-full text-center">
            {/* Trust badges strip */}
            <div className="flex flex-wrap justify-center gap-4 mb-8 text-sm text-indigo-600 font-medium">
              <span className="flex items-center gap-1">
                <Zap className="w-4 h-4" />
                Follow-Up Automation Built-In
              </span>
              <span className="flex items-center gap-1">
                <Users className="w-4 h-4" />
                Unlimited Members on Premium
              </span>
              <span className="flex items-center gap-1">
                <Star className="w-4 h-4" />
                Loved by SMB Teams
              </span>
            </div>

            {/* Main headline with glow effect */}
            <h1 className="text-4xl md:text-6xl lg:text-7xl font-bold text-gray-900 mb-6 leading-tight">
              <span className="relative inline-block">
                <span className="bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent animate-pulse">
                  Follow-Up Automations for Everyone
                </span>
                <div className="absolute -bottom-2 left-0 right-0 h-1 bg-gradient-to-r from-indigo-400 to-purple-400 transform scale-x-0 animate-expand-line"></div>
              </span>
              <br />
              <span className="relative inline-block mt-4">
                Pay per workspace—not per user.
              </span>
            </h1>

            {/* Key Feature Badges */}
            <div className="flex flex-wrap justify-center gap-4 mb-8">
              <div className="bg-white/90 backdrop-blur-sm border border-indigo-200 rounded-full px-6 py-3 shadow-lg animate-fadeInUp" style={{ animationDelay: '0.2s' }}>
                <div className="flex items-center gap-2 text-indigo-700 font-semibold">
                  <DollarSign className="w-5 h-5" />
                  <span>Per Workspace Billing</span>
                </div>
              </div>
              <div className="bg-white/90 backdrop-blur-sm border border-green-200 rounded-full px-6 py-3 shadow-lg animate-fadeInUp" style={{ animationDelay: '0.4s' }}>
                <div className="flex items-center gap-2 text-green-700 font-semibold">
                  <Zap className="w-5 h-5" />
                  <span>Follow-Up Automation Built-In</span>
                </div>
              </div>
            </div>

            {/* Subheadline */}
            <p className="text-xl md:text-2xl text-gray-600 mb-4 max-w-4xl mx-auto leading-relaxed">
              TaskChime is the SMB task & follow-up automation platform that saves time and scales with you—while competitors charge per seat.
            </p>
            
            {/* Broader target audience line */}
            <p className="text-lg md:text-xl text-gray-700 mb-6 max-w-5xl mx-auto leading-relaxed font-medium">
              From household reminders to client meetings, from school assignments to business deadlines — TaskChime helps you automate follow-ups so you never miss what matters.
            </p>
            
            {/* Free messaging */}
            <p className="text-lg text-indigo-600 font-semibold mb-8">
              ✨ Start free without credit card • No setup fees • Cancel anytime
            </p>

            {/* CTA Buttons */}
            <div className="flex flex-col sm:flex-row gap-4 justify-center items-center mb-12">
              <button 
                onClick={() => isLoggedIn ? navigate('/dashboard') : setShowLoginModal(true)}
                className="group bg-indigo-600 hover:bg-indigo-700 text-white px-8 py-4 rounded-xl text-lg font-semibold transition-all duration-300 transform hover:scale-105 hover:shadow-xl flex items-center gap-2"
              >
                {isLoggedIn ? 'Go to Dashboard' : 'Start Free'}
                <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
              </button>
              
              <button 
                onClick={() => scrollToSection('pricing-slider')}
                className="group border-2 border-indigo-600 text-indigo-600 hover:bg-indigo-50 px-8 py-4 rounded-xl text-lg font-semibold transition-all duration-300 flex items-center gap-2"
              >
                See Pricing Advantage
                <ChevronDown className="w-5 h-5 group-hover:translate-y-1 transition-transform" />
              </button>
            </div>

            {/* Hero stats with animations */}
            <div className="flex flex-wrap justify-center gap-8 text-center">
              <div className="animate-fadeInUp" style={{ animationDelay: '0.2s' }}>
                <div className="text-2xl font-bold text-indigo-600 animate-pulse">10,000+</div>
                <div className="text-gray-600">Active Users</div>
              </div>
              <div className="animate-fadeInUp" style={{ animationDelay: '0.4s' }}>
                <div className="text-2xl font-bold text-indigo-600 animate-pulse">99.9%</div>
                <div className="text-gray-600">Uptime</div>
              </div>
              <div className="animate-fadeInUp" style={{ animationDelay: '0.6s' }}>
                <div className="text-2xl font-bold text-indigo-600 animate-pulse">4.8/5</div>
                <div className="text-gray-600">User Rating</div>
              </div>
            </div>
            
            {/* Social proof ticker - Dynamic rotation */}
            <div className="mt-12 flex justify-center">
              <div className="bg-green-50 border-2 border-green-200 rounded-2xl px-8 py-4 shadow-xl transition-all duration-500">
                <div className="flex items-center gap-3 text-base text-gray-700">
                  <div className="w-3 h-3 bg-green-500 rounded-full animate-pulse"></div>
                  <span>💚 <strong className="text-green-800">{socialProofTickers[currentTickerIndex].name}</strong> {socialProofTickers[currentTickerIndex].action}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Value Proposition Row with Integrated Screenshots - Conversion Optimized */}
      <section id="animate-value-props" className="py-20 bg-white overflow-hidden">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className={`transition-all duration-1000 ${
            isVisible['animate-value-props'] ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'
          }`}>
            
            {/* Section Header */}
            <div className="text-center mb-20">
              <h2 className="text-4xl md:text-5xl font-bold text-gray-900 mb-6">
                Why Choose <span className="text-indigo-600 animate-pulse">TaskChime?</span>
              </h2>
              <p className="text-xl text-gray-600 max-w-3xl mx-auto">
                Built specifically for SMBs who need powerful automation without the enterprise complexity
              </p>
            </div>

            {/* Row 1: Follow-Up Automation with Screenshot */}
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-8 items-center mb-20">
              <div className="lg:col-span-3 order-2 lg:order-1">
                <div className="bg-gradient-to-br from-blue-50 to-indigo-50 rounded-3xl p-8 lg:p-10 hover:shadow-2xl transition-all duration-500 transform hover:-translate-y-1 border border-blue-100">
                  <div className="w-20 h-20 bg-gradient-to-br from-blue-500 to-indigo-600 rounded-2xl flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                    <Zap className="w-10 h-10 text-white" />
                  </div>
                  <h3 className="text-3xl lg:text-4xl font-bold text-gray-900 mb-6">Follow-Up Automation</h3>
                  <p className="text-gray-600 leading-relaxed mb-8 text-lg">
                    Native reminders across Email, SMS, and WhatsApp. Never let important tasks slip through the cracks again.
                  </p>
                  <div className="flex gap-3">
                    <div className="bg-white rounded-full p-3 shadow-lg animate-bounce">
                      <Mail className="w-6 h-6 text-indigo-600" />
                    </div>
                    <div className="bg-white rounded-full p-3 shadow-lg animate-bounce" style={{ animationDelay: '0.1s' }}>
                      <Smartphone className="w-6 h-6 text-indigo-600" />
                    </div>
                    <div className="bg-white rounded-full p-3 shadow-lg animate-bounce" style={{ animationDelay: '0.2s' }}>
                      <MessageSquare className="w-6 h-6 text-indigo-600" />
                    </div>
                  </div>
                </div>
              </div>
              
              <div className="lg:col-span-2 order-1 lg:order-2">
                {featureImages && featureImages.filter(img => img.is_active && img.position === 1).length > 0 ? (
                  <div className="relative">
                    <div className="bg-white rounded-2xl shadow-2xl overflow-hidden border border-gray-200 transform hover:scale-105 transition-all duration-300">
                      <div className="aspect-[4/3] w-full">
                        <img 
                          src={featureImages.filter(img => img.is_active && img.position === 1)[0].image_url.startsWith('http') ? 
                                featureImages.filter(img => img.is_active && img.position === 1)[0].image_url : 
                                `${BACKEND_URL}${featureImages.filter(img => img.is_active && img.position === 1)[0].image_url}`}
                          alt="TaskChime Follow-up Automation"
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            console.log('Image failed to load:', e.target.src);
                            e.target.style.display = 'none';
                            e.target.nextSibling.style.display = 'flex';
                          }}
                        />
                        <div className="w-full h-full bg-gradient-to-br from-indigo-100 to-purple-100 flex items-center justify-center" style={{ display: 'none' }}>
                          <div className="text-center">
                            <Zap className="w-16 h-16 text-indigo-600 mx-auto mb-4 animate-pulse" />
                            <p className="text-lg font-semibold text-gray-700">Follow-up Dashboard</p>
                          </div>
                        </div>
                      </div>
                    </div>
                    <div className="absolute -top-4 -right-4 bg-indigo-600 text-white px-4 py-2 rounded-full text-sm font-bold animate-pulse">
                      Automation Hub
                    </div>
                  </div>
                ) : (
                  <div className="bg-gradient-to-br from-indigo-100 to-purple-100 rounded-2xl aspect-[4/3] flex items-center justify-center shadow-2xl">
                    <div className="text-center">
                      <Zap className="w-16 h-16 text-indigo-600 mx-auto mb-4 animate-pulse" />
                      <p className="text-lg font-semibold text-gray-700">Follow-up Automation</p>
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Row 2: Per Workspace Pricing with Screenshot */}
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-8 items-center mb-20">
              <div className="lg:col-span-2 order-1">
                {featureImages && featureImages.filter(img => img.is_active && img.position === 2).length > 0 ? (
                  <div className="relative">
                    <div className="bg-white rounded-2xl shadow-2xl overflow-hidden border border-gray-200 transform hover:scale-105 transition-all duration-300">
                      <div className="aspect-[4/3] w-full">
                        <img 
                          src={featureImages.filter(img => img.is_active && img.position === 2)[0].image_url.startsWith('http') ? 
                                featureImages.filter(img => img.is_active && img.position === 2)[0].image_url : 
                                `${BACKEND_URL}${featureImages.filter(img => img.is_active && img.position === 2)[0].image_url}`}
                          alt="TaskChime Pricing Dashboard"
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            console.log('Image failed to load:', e.target.src);
                            e.target.style.display = 'none';
                            e.target.nextSibling.style.display = 'flex';
                          }}
                        />
                        <div className="w-full h-full bg-gradient-to-br from-green-100 to-emerald-100 flex items-center justify-center" style={{ display: 'none' }}>
                          <div className="text-center">
                            <DollarSign className="w-16 h-16 text-green-600 mx-auto mb-4 animate-pulse" />
                            <p className="text-lg font-semibold text-gray-700">Pricing Dashboard</p>
                          </div>
                        </div>
                      </div>
                    </div>
                    <div className="absolute -top-4 -left-4 bg-green-600 text-white px-4 py-2 rounded-full text-sm font-bold animate-pulse">
                      Save Money
                    </div>
                  </div>
                ) : (
                  <div className="bg-gradient-to-br from-green-100 to-emerald-100 rounded-2xl aspect-[4/3] flex items-center justify-center shadow-2xl">
                    <div className="text-center">
                      <DollarSign className="w-16 h-16 text-green-600 mx-auto mb-4 animate-pulse" />
                      <p className="text-lg font-semibold text-gray-700">Transparent Pricing</p>
                    </div>
                  </div>
                )}
              </div>
              
              <div className="lg:col-span-3 order-2">
                <div className="bg-gradient-to-br from-green-50 to-emerald-50 rounded-3xl p-8 lg:p-10 hover:shadow-2xl transition-all duration-500 transform hover:-translate-y-1 border border-green-100">
                  <div className="w-20 h-20 bg-gradient-to-br from-green-500 to-emerald-600 rounded-2xl flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                    <DollarSign className="w-10 h-10 text-white" />
                  </div>
                  <h3 className="text-3xl lg:text-4xl font-bold text-gray-900 mb-6">Per Workspace Pricing</h3>
                  <p className="text-gray-600 leading-relaxed mb-8 text-lg">
                    No per-user tax. Add 5, 15, or 50 members freely without costs scaling out of control.
                  </p>
                  <div className="flex items-center gap-3 bg-white rounded-2xl p-4 shadow-lg">
                    <Users className="w-8 h-8 text-green-600 animate-pulse" />
                    <span className="text-green-700 font-bold text-lg">Unlimited team growth</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Row 3: Built for SMB Speed with Screenshot */}
            <div className="grid grid-cols-1 lg:grid-cols-5 gap-8 items-center">
              <div className="lg:col-span-3 order-2 lg:order-1">
                <div className="bg-gradient-to-br from-purple-50 to-violet-50 rounded-3xl p-8 lg:p-10 hover:shadow-2xl transition-all duration-500 transform hover:-translate-y-1 border border-purple-100">
                  <div className="w-20 h-20 bg-gradient-to-br from-purple-500 to-violet-600 rounded-2xl flex items-center justify-center mb-6 group-hover:scale-110 transition-transform duration-300">
                    <Target className="w-10 h-10 text-white" />
                  </div>
                  <h3 className="text-3xl lg:text-4xl font-bold text-gray-900 mb-6">Built for SMB Speed</h3>
                  <p className="text-gray-600 leading-relaxed mb-8 text-lg">
                    Pre-built templates, smart task reminders, and instant WhatsApp notifications get you moving fast.
                  </p>
                  <div className="flex gap-3">
                    <div className="bg-white rounded-full p-3 shadow-lg animate-bounce">
                      <Clock className="w-6 h-6 text-purple-600" />
                    </div>
                    <div className="bg-white rounded-full p-3 shadow-lg animate-bounce" style={{ animationDelay: '0.1s' }}>
                      <Bell className="w-6 h-6 text-purple-600" />
                    </div>
                    <div className="bg-white rounded-full p-3 shadow-lg animate-bounce" style={{ animationDelay: '0.2s' }}>
                      <BarChart3 className="w-6 h-6 text-purple-600" />
                    </div>
                  </div>
                </div>
              </div>
              
              <div className="lg:col-span-2 order-1 lg:order-2">
                {featureImages && featureImages.filter(img => img.is_active && img.position === 3).length > 0 ? (
                  <div className="relative">
                    <div className="bg-white rounded-2xl shadow-2xl overflow-hidden border border-gray-200 transform hover:scale-105 transition-all duration-300">
                      <div className="aspect-[4/3] w-full">
                        <img 
                          src={featureImages.filter(img => img.is_active && img.position === 3)[0].image_url.startsWith('http') ? 
                                featureImages.filter(img => img.is_active && img.position === 3)[0].image_url : 
                                `${BACKEND_URL}${featureImages.filter(img => img.is_active && img.position === 3)[0].image_url}`}
                          alt="TaskChime SMB Dashboard"
                          className="w-full h-full object-cover"
                          onError={(e) => {
                            console.log('Image failed to load:', e.target.src);
                            e.target.style.display = 'none';
                            e.target.nextSibling.style.display = 'flex';
                          }}
                        />
                        <div className="w-full h-full bg-gradient-to-br from-purple-100 to-violet-100 flex items-center justify-center" style={{ display: 'none' }}>
                          <div className="text-center">
                            <Target className="w-16 h-16 text-purple-600 mx-auto mb-4 animate-pulse" />
                            <p className="text-lg font-semibold text-gray-700">SMB Dashboard</p>
                          </div>
                        </div>
                      </div>
                    </div>
                    <div className="absolute -top-4 -right-4 bg-purple-600 text-white px-4 py-2 rounded-full text-sm font-bold animate-pulse">
                      Fast Setup
                    </div>
                  </div>
                ) : (
                  <div className="bg-gradient-to-br from-purple-100 to-violet-100 rounded-2xl aspect-[4/3] flex items-center justify-center shadow-2xl">
                    <div className="text-center">
                      <Target className="w-16 h-16 text-purple-600 mx-auto mb-4 animate-pulse" />
                      <p className="text-lg font-semibold text-gray-700">SMB Dashboard</p>
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Competitive Advantage Section */}
      <section id="animate-competition" className="py-20 bg-gradient-to-br from-gray-50 to-indigo-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className={`transition-all duration-1000 ${
            isVisible['animate-competition'] ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'
          }`}>
            
            {/* Section Header */}
            <div className="text-center mb-16">
              <h2 className="text-4xl md:text-5xl font-bold text-gray-900 mb-6">
                Stop Paying a <span className="text-red-500">Tax</span> on Collaboration
              </h2>
              <p className="text-xl text-gray-600 max-w-4xl mx-auto leading-relaxed">
                Asana, Trello, ClickUp, and Monday charge per user. TaskChime charges per workspace (Pro) or one flat rate (Premium). 
                Add 5, 15, or 50 members without fear of costs scaling out of control.
              </p>
            </div>

            {/* Comparison Table - Desktop Table, Mobile Carousel */}
            <div className="bg-white rounded-2xl shadow-2xl overflow-hidden">
              {/* Desktop Table */}
              <div className="hidden md:block overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="bg-gradient-to-r from-indigo-600 to-purple-600 text-white">
                      <th className="px-6 py-4 text-left font-semibold">Tool</th>
                      <th className="px-6 py-4 text-left font-semibold">Pricing Model</th>
                      <th className="px-6 py-4 text-center font-semibold">10 Members</th>
                      <th className="px-6 py-4 text-center font-semibold">20 Members</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr className="bg-green-50 border-l-4 border-green-500">
                      <td className="px-6 py-4 font-bold text-green-700">TaskChime Pro</td>
                      <td className="px-6 py-4 text-gray-700">
                        ${billingCycle === 'monthly' 
                          ? `${getPlanDetails('PRO').monthly_price / 100} / workspace` 
                          : `${Math.round(getPlanDetails('PRO').monthly_price * 10 / 12 / 100)} / workspace (${getPlanDetails('PRO').monthly_price / 100}/mo billed annually)`
                        }
                      </td>
                      <td className="px-6 py-4 text-center font-bold text-green-600">
                        ${billingCycle === 'monthly' 
                          ? getPlanDetails('PRO').monthly_price / 100
                          : Math.round(getPlanDetails('PRO').monthly_price * 10 / 12 / 100)
                        }
                      </td>
                      <td className="px-6 py-4 text-center font-bold text-green-600">
                        ${billingCycle === 'monthly' 
                          ? getPlanDetails('PRO').monthly_price / 100
                          : Math.round(getPlanDetails('PRO').monthly_price * 10 / 12 / 100)
                        }
                      </td>
                    </tr>
                    <tr className="bg-emerald-50 border-l-4 border-emerald-500">
                      <td className="px-6 py-4 font-bold text-emerald-700">TaskChime Premium</td>
                      <td className="px-6 py-4 text-gray-700">
                        ${billingCycle === 'monthly'
                          ? `${getPlanDetails('PREMIUM').monthly_price / 100} flat (unlimited workspaces)`
                          : `${Math.round(getPlanDetails('PREMIUM').monthly_price * 10 / 12 / 100)} flat (${getPlanDetails('PREMIUM').monthly_price / 100}/mo billed annually)`
                        }
                      </td>
                      <td className="px-6 py-4 text-center font-bold text-emerald-600">
                        ${billingCycle === 'monthly'
                          ? getPlanDetails('PREMIUM').monthly_price / 100
                          : Math.round(getPlanDetails('PREMIUM').monthly_price * 10 / 12 / 100)
                        }
                      </td>
                      <td className="px-6 py-4 text-center font-bold text-emerald-600">
                        ${billingCycle === 'monthly'
                          ? getPlanDetails('PREMIUM').monthly_price / 100
                          : Math.round(getPlanDetails('PREMIUM').monthly_price * 10 / 12 / 100)
                        }
                      </td>
                    </tr>
                    <tr className="border-b border-gray-200 hover:bg-gray-50">
                      <td className="px-6 py-4 font-semibold">Asana Starter</td>
                      <td className="px-6 py-4 text-gray-600">$10.99–$13.49/user</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$110–135</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$220–270</td>
                    </tr>
                    <tr className="border-b border-gray-200 hover:bg-gray-50">
                      <td className="px-6 py-4 font-semibold">Trello Premium</td>
                      <td className="px-6 py-4 text-gray-600">~$10–12.50/user</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$100–125</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$200–250</td>
                    </tr>
                    <tr className="border-b border-gray-200 hover:bg-gray-50">
                      <td className="px-6 py-4 font-semibold">ClickUp Unlimited</td>
                      <td className="px-6 py-4 text-gray-600">~$7–10/user</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$70–100</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$140–200</td>
                    </tr>
                    <tr className="hover:bg-gray-50">
                      <td className="px-6 py-4 font-semibold">Monday Standard</td>
                      <td className="px-6 py-4 text-gray-600">~$14/user (min 3)</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$140</td>
                      <td className="px-6 py-4 text-center text-red-600 font-semibold">~$280</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              {/* Mobile Carousel */}
              <div className="md:hidden">
                <div className="bg-gradient-to-r from-indigo-600 to-purple-600 text-white p-4 text-center">
                  <h3 className="font-semibold">Price Comparison</h3>
                  <p className="text-sm opacity-90">Swipe to compare →</p>
                </div>
                
                <div className="flex overflow-x-auto snap-x snap-mandatory gap-4 p-4" style={{ scrollbarWidth: 'none', msOverflowStyle: 'none' }}>
                  {/* TaskChime Pro Card */}
                  <div className="flex-none w-72 snap-center bg-green-50 border-l-4 border-green-500 rounded-xl p-6">
                    <h4 className="font-bold text-green-700 text-lg mb-2">TaskChime Pro</h4>
                    <p className="text-gray-700 mb-4">
                      ${billingCycle === 'monthly' 
                        ? `${getPlanDetails('PRO').monthly_price / 100} / workspace` 
                        : `${Math.round(getPlanDetails('PRO').monthly_price * 10 / 12 / 100)} / workspace (${getPlanDetails('PRO').monthly_price / 100}/mo billed annually)`
                      }
                    </p>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm text-gray-600">10 Members:</span>
                        <span className="font-bold text-green-600">
                          ${billingCycle === 'monthly' 
                            ? getPlanDetails('PRO').monthly_price / 100
                            : Math.round(getPlanDetails('PRO').monthly_price * 10 / 12 / 100)
                          }
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm text-gray-600">20 Members:</span>
                        <span className="font-bold text-green-600">
                          ${billingCycle === 'monthly' 
                            ? getPlanDetails('PRO').monthly_price / 100
                            : Math.round(getPlanDetails('PRO').monthly_price * 10 / 12 / 100)
                          }
                        </span>
                      </div>
                    </div>
                  </div>
                  
                  {/* TaskChime Premium Card */}
                  <div className="flex-none w-72 snap-center bg-emerald-50 border-l-4 border-emerald-500 rounded-xl p-6">
                    <h4 className="font-bold text-emerald-700 text-lg mb-2">TaskChime Premium</h4>
                    <p className="text-gray-700 mb-4">
                      ${billingCycle === 'monthly'
                        ? `${getPlanDetails('PREMIUM').monthly_price / 100} flat (unlimited)`
                        : `${Math.round(getPlanDetails('PREMIUM').monthly_price * 10 / 12 / 100)} flat (${getPlanDetails('PREMIUM').monthly_price / 100}/mo billed annually)`
                      }
                    </p>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm text-gray-600">10 Members:</span>
                        <span className="font-bold text-emerald-600">
                          ${billingCycle === 'monthly'
                            ? getPlanDetails('PREMIUM').monthly_price / 100
                            : Math.round(getPlanDetails('PREMIUM').monthly_price * 10 / 12 / 100)
                          }
                        </span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm text-gray-600">20 Members:</span>
                        <span className="font-bold text-emerald-600">
                          ${billingCycle === 'monthly'
                            ? getPlanDetails('PREMIUM').monthly_price / 100
                            : Math.round(getPlanDetails('PREMIUM').monthly_price * 10 / 12 / 100)
                          }
                        </span>
                      </div>
                    </div>
                  </div>
                  
                  {/* Competitor Cards */}
                  <div className="flex-none w-72 snap-center bg-white border border-gray-200 rounded-xl p-6">
                    <h4 className="font-semibold text-lg mb-2">Asana Starter</h4>
                    <p className="text-gray-600 mb-4">$10.99–$13.49/user</p>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm">10 Members:</span>
                        <span className="font-semibold text-red-600">~$110–135</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm">20 Members:</span>
                        <span className="font-semibold text-red-600">~$220–270</span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex-none w-72 snap-center bg-white border border-gray-200 rounded-xl p-6">
                    <h4 className="font-semibold text-lg mb-2">Trello Premium</h4>
                    <p className="text-gray-600 mb-4">~$10–12.50/user</p>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm">10 Members:</span>
                        <span className="font-semibold text-red-600">~$100–125</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm">20 Members:</span>
                        <span className="font-semibold text-red-600">~$200–250</span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex-none w-72 snap-center bg-white border border-gray-200 rounded-xl p-6">
                    <h4 className="font-semibold text-lg mb-2">ClickUp Unlimited</h4>
                    <p className="text-gray-600 mb-4">~$7–10/user</p>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm">10 Members:</span>
                        <span className="font-semibold text-red-600">~$70–100</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm">20 Members:</span>
                        <span className="font-semibold text-red-600">~$140–200</span>
                      </div>
                    </div>
                  </div>
                  
                  <div className="flex-none w-72 snap-center bg-white border border-gray-200 rounded-xl p-6">
                    <h4 className="font-semibold text-lg mb-2">Monday Standard</h4>
                    <p className="text-gray-600 mb-4">~$14/user (min 3)</p>
                    <div className="space-y-2">
                      <div className="flex justify-between">
                        <span className="text-sm">10 Members:</span>
                        <span className="font-semibold text-red-600">~$140</span>
                      </div>
                      <div className="flex justify-between">
                        <span className="text-sm">20 Members:</span>
                        <span className="font-semibold text-red-600">~$280</span>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
              
              {/* Table Footer */}
              <div className="bg-gray-50 px-6 py-3 text-sm text-gray-600 text-center">
                Competitor pricing verified as of September 2025
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Interactive Pricing Slider - Sticky on Desktop */}
      <section id="pricing-slider" className="py-20 bg-white relative">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-4xl md:text-5xl font-bold text-gray-900 mb-6">
              See How Much You Save As Your Team Grows
            </h2>
            <p className="text-xl text-gray-600 max-w-2xl mx-auto">
              Adjust the sliders below to see real-time cost comparisons
            </p>
          </div>

          <div className="lg:grid lg:grid-cols-5 lg:gap-12 lg:items-start">
            {/* Sticky Slider Card - Desktop Only */}
            <div className="lg:col-span-2 lg:sticky lg:top-8">
              <div className="bg-gradient-to-br from-indigo-50 to-purple-50 rounded-3xl p-8 md:p-12 shadow-xl">
                {/* Controls */}
                <div className="space-y-8 mb-12">
                  
                  {/* Team Members Slider */}
                  <div>
                    <label className="block text-sm font-semibold text-gray-700 mb-3">
                      Team Members: <span className="text-indigo-600 text-lg">{teamMembers}</span>
                      {selectedPlan === 'pro' && (
                        <span className="text-xs text-gray-500 ml-2">
                          (Max {getPlanDetails('PRO').max_members || 10} per workspace)
                        </span>
                      )}
                    </label>
                    <input
                      type="range"
                      min="1"
                      max={getMaxTeamMembers()}
                      value={teamMembers}
                      onChange={(e) => handleTeamMembersChange(parseInt(e.target.value))}
                      className="w-full h-3 bg-gray-200 rounded-lg appearance-none cursor-pointer slider"
                    />
                    <div className="flex justify-between text-xs text-gray-500 mt-1">
                      <span>1</span>
                      <span>{getMaxTeamMembers()}</span>
                    </div>
                  </div>

                  {/* Workspaces Slider - Disabled for Premium */}
                  <div>
                    <label className="block text-sm font-semibold text-gray-700 mb-3">
                      Workspaces: <span className="text-indigo-600 text-lg">
                        {selectedPlan === 'premium' ? 'Unlimited' : workspaces}
                      </span>
                      {selectedPlan === 'pro' && workspaces > 1 && (
                        <span className="text-xs text-gray-500 ml-2">
                          (~{Math.ceil(teamMembers / workspaces)} members each)
                        </span>
                      )}
                    </label>
                    {selectedPlan === 'premium' ? (
                      <div className="w-full h-12 bg-gradient-to-r from-purple-100 to-indigo-100 rounded-lg flex items-center justify-center border-2 border-purple-300">
                        <span className="text-purple-700 font-bold text-lg">∞ Unlimited Workspaces</span>
                      </div>
                    ) : (
                      <>
                        <input
                          type="range"
                          min="1"
                          max="10"
                          value={workspaces}
                          onChange={(e) => {
                            const newWorkspaces = parseInt(e.target.value);
                            setWorkspaces(newWorkspaces);
                            
                            // If user manually reduces workspaces, check if it violates member limits
                            const proConfig = getPlanDetails('PRO');
                            const maxMembersPerWorkspace = proConfig.max_members || 10;
                            const maxAllowedMembers = newWorkspaces * maxMembersPerWorkspace;
                            
                            if (teamMembers > maxAllowedMembers) {
                              setTeamMembers(maxAllowedMembers);
                            }
                          }}
                          className="w-full h-3 bg-gray-200 rounded-lg appearance-none cursor-pointer slider"
                        />
                        <div className="flex justify-between text-xs text-gray-500 mt-1">
                          <span>1</span>
                          <span>10</span>
                        </div>
                      </>
                    )}
                  </div>

                  {/* Auto-scaling explanation for Pro plan */}
                  {selectedPlan === 'pro' && workspaces > 1 && (
                    <div className="bg-blue-50 border border-blue-200 rounded-lg p-3">
                      <div className="flex items-start gap-2">
                        <Info className="w-4 h-4 text-blue-600 mt-0.5 flex-shrink-0" />
                        <div className="text-xs text-blue-700">
                          <strong>Auto-scaled:</strong> With {teamMembers} members and max {getPlanDetails('PRO').max_members || 10} per workspace, you need {workspaces} workspace{workspaces > 1 ? 's' : ''}.
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Plan Selection - Show both Pro and Premium */}
                  <div>
                    <label className="block text-sm font-semibold text-gray-700 mb-3">TaskChime Plan</label>
                    <div className="space-y-2">
                      <label className="flex items-center">
                        <input
                          type="radio"
                          value="pro"
                          checked={selectedPlan === 'pro'}
                          onChange={(e) => setSelectedPlan(e.target.value)}
                          className="mr-2"
                        />
                        <span className="text-sm">Pro (${getPlanDetails('PRO').monthly_price / 100}/workspace)</span>
                      </label>
                      <label className="flex items-center">
                        <input
                          type="radio"
                          value="premium"
                          checked={selectedPlan === 'premium'}
                          onChange={(e) => setSelectedPlan(e.target.value)}
                          className="mr-2"
                        />
                        <span className="text-sm">Premium (${getPlanDetails('PREMIUM').monthly_price / 100} flat - unlimited workspaces)</span>
                      </label>
                    </div>
                  </div>
                </div>

                {/* Billing Toggle */}
                <div className="flex justify-center mb-8">
                  <div className="bg-white rounded-xl p-2 flex shadow-lg">
                    <button
                      onClick={() => setBillingCycle('monthly')}
                      className={`px-6 py-2 rounded-lg font-semibold transition-all ${
                        billingCycle === 'monthly' 
                          ? 'bg-indigo-600 text-white' 
                          : 'text-gray-600 hover:text-indigo-600'
                      }`}
                    >
                      Monthly
                    </button>
                    <button
                      onClick={() => setBillingCycle('annual')}
                      className={`px-6 py-2 rounded-lg font-semibold transition-all ${
                        billingCycle === 'annual' 
                          ? 'bg-indigo-600 text-white' 
                          : 'text-gray-600 hover:text-indigo-600'
                      }`}
                    >
                      Annual <span className="text-xs">(2 months free)</span>
                    </button>
                  </div>
                </div>
              </div>
            </div>

            {/* Cost Comparison Chart */}
            <div className="lg:col-span-3 mt-8 lg:mt-0">
              <div className="bg-white rounded-2xl p-8 shadow-lg border border-gray-200">
                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
                  
                  {/* TaskChime */}
                  <div className="text-center">
                    <div className="text-sm font-semibold text-gray-700 mb-2">TaskChime {selectedPlan === 'pro' ? 'Pro' : 'Premium'}</div>
                    <div className="bg-gradient-to-br from-green-500 to-emerald-600 text-white rounded-xl p-4 mb-2 relative overflow-hidden">
                      <div className="text-2xl font-bold">${taskChimeCost}</div>
                      <div className="text-xs opacity-90">/month</div>
                      <Crown className="absolute top-2 right-2 w-5 h-5 opacity-30" />
                    </div>
                    <div className="text-xs text-green-600 font-semibold">
                      {savings > 0 ? `Save $${savings}/mo` : 'Best Value'}
                    </div>
                  </div>

                  {/* Competitors */}
                  {Object.entries(competitorCosts).map(([competitor, cost]) => (
                    <div key={competitor} className="text-center">
                      <div className="text-sm font-semibold text-gray-700 mb-2 capitalize">{competitor}</div>
                      <div className="bg-gray-100 border-2 border-gray-200 rounded-xl p-4 mb-2 relative">
                        <div className="text-2xl font-bold text-gray-800">${cost}</div>
                        <div className="text-xs text-gray-600">/month</div>
                        {cost > taskChimeCost && (
                          <ArrowUp className="absolute top-2 right-2 w-4 h-4 text-red-500" />
                        )}
                      </div>
                      <div className="text-xs text-red-500 font-semibold">
                        {cost > taskChimeCost ? `+$${cost - taskChimeCost} more` : ''}
                      </div>
                    </div>
                  ))}
                </div>

                {/* Savings Highlight */}
                {savings > 0 && (
                  <div className="mt-8 bg-gradient-to-r from-green-50 to-emerald-50 border border-green-200 rounded-xl p-6 text-center">
                    <div className="text-2xl font-bold text-green-600 mb-2">
                      Save up to ${savings}/month vs competitors
                    </div>
                    <div className="text-green-700">
                      That's ${savings * 12}/year in savings with TaskChime!
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Pricing Section - Using Old Homepage Content with Single Row */}
      <section id="animate-pricing" className="py-24 bg-gradient-to-br from-slate-50 to-indigo-50">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className={`transition-all duration-1000 ${
            isVisible['animate-pricing'] ? 'opacity-100 translate-y-0' : 'opacity-0 translate-y-10'
          }`}>
            
            <div className="text-center mb-16">
              <h2 className="text-4xl sm:text-5xl font-bold text-gray-900 mb-6">
                Simple, <span className="bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">transparent pricing</span>
              </h2>
              <p className="text-xl text-gray-600">
                Start free, upgrade when you need more power
              </p>
            </div>

            {/* Single Row Layout for Desktop */}
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 xl:gap-8 max-w-7xl mx-auto">
              {['FREE', 'PRO', 'PREMIUM'].map((planKey, index) => {
                const planConfig = planConfigurations.find(p => p.plan_name === planKey);
                const isPopular = planKey === 'PREMIUM';
                const isPro = planKey === 'PRO';
                
                // Static features based on plan
                const staticFeatures = {
                  'FREE': [
                    'Email notifications',
                    'Basic task management', 
                    'Basic Analytics',
                    'Basic support'
                  ],
                  'PRO': [
                    'Everything in Free, plus:',
                    'SMS & WhatsApp notifications',
                    'Analytics',
                    'Priority support',
                    'Team collaboration tools'
                  ],
                  'PREMIUM': [
                    'Everything in Pro, plus:',
                    'Brand Personalisation',
                    'Advanced Analytics & Member Performance',
                    'Custom integrations'
                  ]
                };

                // Dynamic features from admin config
                const dynamicFeatures = [];
                if (planConfig) {
                  const memberLimit = planConfig.max_members === -1 ? 'Unlimited' : planConfig.max_members;
                  dynamicFeatures.push(`${memberLimit} members per workspace`);
                  
                  const workspaceLimit = planConfig.max_workspaces === -1 ? 'Unlimited' : planConfig.max_workspaces;
                  dynamicFeatures.push(`${workspaceLimit} workspaces`);
                  
                  const taskLimit = planConfig.max_tasks_per_workspace === -1 ? 'Unlimited' : planConfig.max_tasks_per_workspace;
                  dynamicFeatures.push(`${taskLimit} tasks per workspace`);
                }

                const allFeatures = [...dynamicFeatures, ...staticFeatures[planKey]];
                const price = planConfig ? (planConfig.monthly_price / 100).toFixed(0) : (planKey === 'PRO' ? '20' : planKey === 'PREMIUM' ? '50' : '0');

                return (
                  <div 
                    key={planKey}
                    className={`rounded-2xl p-6 xl:p-8 shadow-lg hover:shadow-xl transition-all duration-300 transform hover:-translate-y-2 relative ${
                      isPro 
                        ? 'bg-gradient-to-br from-indigo-600 to-purple-600' 
                        : isPopular 
                        ? 'bg-white transform scale-105 hover:scale-110'
                        : 'bg-white hover:scale-105'
                    }`}
                  >
                    {isPopular && (
                      <div className="absolute -top-4 left-1/2 transform -translate-x-1/2">
                        <div className="bg-gradient-to-r from-purple-600 to-indigo-600 text-white px-4 py-1 rounded-full text-sm font-semibold whitespace-nowrap">
                          Most Popular
                        </div>
                      </div>
                    )}
                    
                    <div className="text-center mb-6 xl:mb-8">
                      <h3 className={`text-2xl font-bold mb-2 ${isPro ? 'text-white' : 'text-gray-900'}`}>
                        {planKey === 'FREE' ? 'Free' : planKey === 'PRO' ? 'Pro' : 'Premium'}
                      </h3>
                      <div className={`text-4xl xl:text-5xl font-bold mb-2 ${isPro ? 'text-white' : 'text-gray-900'}`}>
                        ${price}
                      </div>
                      <p className={`text-sm xl:text-base ${isPro ? 'text-indigo-100' : 'text-gray-600'}`}>
                        {planKey === 'FREE' ? 'Perfect for individuals getting started' : 
                         planKey === 'PRO' ? 'Per workspace per month' : 'For growing businesses'}
                      </p>
                    </div>
                    
                    <ul className="space-y-3 mb-6 xl:mb-8">
                      {allFeatures.map((feature, featureIndex) => (
                        <li key={featureIndex} className="flex items-start">
                          <CheckCircle className={`w-4 h-4 xl:w-5 xl:h-5 mr-3 mt-0.5 flex-shrink-0 ${isPro ? 'text-white' : 'text-green-500'}`} />
                          <span className={`text-sm xl:text-base ${
                            isPro ? 'text-white' : 'text-gray-900'
                          } ${feature.includes('Everything in') ? 'font-medium' : ''}`}>
                            {feature}
                          </span>
                        </li>
                      ))}
                    </ul>
                    
                    <button 
                      onClick={() => isLoggedIn ? navigate('/dashboard?tab=billing') : setShowLoginModal(true)}
                      className={`w-full py-3 rounded-xl font-semibold transition-all duration-300 transform hover:scale-105 text-sm xl:text-base ${
                        isPro 
                          ? 'bg-white text-indigo-600 hover:bg-gray-50' 
                          : isPopular 
                          ? 'bg-gradient-to-r from-purple-600 to-indigo-600 text-white hover:from-purple-700 hover:to-indigo-700'
                          : 'bg-indigo-600 text-white hover:bg-indigo-700'
                      }`}
                    >
                      {planKey === 'FREE' ? 'Get Started Free' : 'Start Free Trial'}
                    </button>
                  </div>
                );
              })}
            </div>

            {/* Annual billing note */}
            <div className="text-center mt-12">
              <div className="inline-flex items-center gap-2 bg-green-50 border border-green-200 rounded-xl px-6 py-3">
                <CheckCircle className="w-5 h-5 text-green-500" />
                <span className="text-green-700 font-semibold">
                  Annual billing: Get 2 months free
                </span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* Testimonials Section - Conversion Optimized */}
      <section id="testimonials" className="py-24 bg-white overflow-hidden">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-4xl sm:text-5xl font-bold text-gray-900 mb-6">
              Loved by <span className="bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent animate-pulse">Teams Worldwide</span>
            </h2>
            <p className="text-xl text-gray-600 mb-8">
              See how TaskChime helps small businesses stay organized and productive
            </p>
            {/* Trust indicators */}
            <div className="flex justify-center items-center gap-8 text-sm text-gray-500">
              <div className="flex items-center gap-2">
                <Star className="w-4 h-4 text-yellow-400 fill-current" />
                <span>4.8/5 on review sites</span>
              </div>
              <div className="flex items-center gap-2">
                <CheckCircle className="w-4 h-4 text-green-500" />
                <span>10,000+ happy users</span>
              </div>
            </div>
          </div>

          <div className="grid md:grid-cols-3 gap-8">
            <div className="bg-gradient-to-br from-white to-indigo-50 rounded-2xl p-8 shadow-lg hover:shadow-xl transition-all duration-300 transform hover:-translate-y-2 border border-indigo-100">
              <div className="flex items-center mb-6">
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-blue-500 to-indigo-600 flex items-center justify-center text-white font-bold text-lg mr-4 animate-pulse">
                  JS
                </div>
                <div>
                  <h4 className="font-semibold text-gray-900">James Sullivan</h4>
                  <p className="text-sm text-gray-600">Cafe Owner, Austin, TX</p>
                </div>
              </div>
              <p className="text-gray-700 mb-6 leading-relaxed">
                "TaskChime revolutionized our coffee shop operations! From daily equipment maintenance to weekly deep cleans, everything runs on schedule. Our health inspection scores improved dramatically."
              </p>
              <div className="flex text-yellow-400 mb-4">
                {'★★★★★'.split('').map((star, i) => (
                  <span key={i} className="text-lg animate-bounce" style={{ animationDelay: `${i * 0.1}s` }}>{star}</span>
                ))}
              </div>
              <div className="bg-green-50 border border-green-200 rounded-lg p-3 text-center">
                <span className="text-green-700 font-semibold text-sm">💰 Saved 15 hours/week</span>
              </div>
            </div>

            <div className="bg-gradient-to-br from-white to-purple-50 rounded-2xl p-8 shadow-lg hover:shadow-xl transition-all duration-300 transform hover:-translate-y-2 border border-purple-100">
              <div className="flex items-center mb-6">
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-purple-500 to-pink-600 flex items-center justify-center text-white font-bold text-lg mr-4 animate-pulse">
                  PR
                </div>
                <div>
                  <h4 className="font-semibold text-gray-900">Priya Reddy</h4>
                  <p className="text-sm text-gray-600">Operations Manager, Bangalore</p>
                </div>
              </div>
              <p className="text-gray-700 mb-6 leading-relaxed">
                "Finally, a simple tool that doesn't overwhelm our team! Task assignments with recurring reminders ensure our facility maintenance never gets missed. Perfect for our growing tech office."
              </p>
              <div className="flex text-yellow-400 mb-4">
                {'★★★★★'.split('').map((star, i) => (
                  <span key={i} className="text-lg animate-bounce" style={{ animationDelay: `${i * 0.1}s` }}>{star}</span>
                ))}
              </div>
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-3 text-center">
                <span className="text-blue-700 font-semibold text-sm">📈 40% more organized</span>
              </div>
            </div>

            <div className="bg-gradient-to-br from-white to-green-50 rounded-2xl p-8 shadow-lg hover:shadow-xl transition-all duration-300 transform hover:-translate-y-2 border border-green-100">
              <div className="flex items-center mb-6">
                <div className="w-12 h-12 rounded-full bg-gradient-to-br from-green-500 to-emerald-600 flex items-center justify-center text-white font-bold text-lg mr-4 animate-pulse">
                  MJ
                </div>
                <div>
                  <h4 className="font-semibold text-gray-900">Mike Johnson</h4>
                  <p className="text-sm text-gray-600">Factory Supervisor, Detroit</p>
                </div>
              </div>
              <p className="text-gray-700 mb-6 leading-relaxed">
                "Managing 15 production lines was chaos until TaskChime. Now every maintenance schedule, safety check, and shift handover is tracked perfectly. We've reduced downtime by 40%!"
              </p>
              <div className="flex text-yellow-400 mb-4">
                {'★★★★★'.split('').map((star, i) => (
                  <span key={i} className="text-lg animate-bounce" style={{ animationDelay: `${i * 0.1}s` }}>{star}</span>
                ))}
              </div>
              <div className="bg-red-50 border border-red-200 rounded-lg p-3 text-center">
                <span className="text-red-700 font-semibold text-sm">⚡ 40% less downtime</span>
              </div>
            </div>
          </div>
          
          {/* CTA after testimonials */}
          <div className="text-center mt-12">
            <button
              onClick={() => isLoggedIn ? navigate('/dashboard') : setShowLoginModal(true)}
              className="group bg-gradient-to-r from-indigo-600 to-purple-600 text-white px-8 py-4 rounded-xl font-semibold text-lg hover:from-indigo-700 hover:to-purple-700 transition-all duration-300 transform hover:scale-105 shadow-lg animate-pulse"
            >
              Join 10,000+ Happy Users
              <ArrowRight className="w-5 h-5 ml-2 inline group-hover:translate-x-1 transition-transform" />
            </button>
          </div>
        </div>
      </section>

      {/* Case Studies Call-to-Action */}
      <section className="py-16 bg-gradient-to-r from-indigo-600 to-purple-600">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <h2 className="text-3xl sm:text-4xl font-bold text-white mb-4">
            See How Different Professionals Use TaskChime
          </h2>
          <p className="text-xl text-indigo-100 mb-8">
            Discover real-world use cases and success stories from our diverse community
          </p>
          <button
            onClick={() => navigate('/case-studies')}
            className="bg-white text-indigo-600 hover:bg-gray-50 font-semibold px-8 py-4 text-lg rounded-full shadow-lg hover:shadow-xl transition-all duration-200 inline-flex items-center gap-2"
          >
            View Case Studies
            <ArrowRight className="w-5 h-5" />
          </button>
        </div>
      </section>

      {/* Featured Blog Section */}
      {featuredBlog ? (
        <section className="py-16 bg-gradient-to-br from-indigo-50 to-purple-50">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="text-center mb-12">
              <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
                Latest from <span className="bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">Our Blog</span>
              </h2>
            </div>
            
            <div className="bg-white rounded-2xl shadow-xl overflow-hidden">
              <div className="p-8 sm:p-12">
                <div className="flex items-center mb-6">
                  <span className="bg-indigo-100 text-indigo-800 px-4 py-2 rounded-full text-sm font-semibold">Featured Article</span>
                </div>
                
                <h3 
                  className="text-2xl sm:text-3xl font-bold text-gray-900 mb-6 leading-tight cursor-pointer hover:text-indigo-600 transition-colors"
                  onClick={() => window.location.href = `/blog/${featuredBlog.slug}`}
                >
                  {featuredBlog.title}
                </h3>
                
                {featuredBlog.excerpt && (
                  <p className="text-gray-600 text-lg mb-8 leading-relaxed">
                    {featuredBlog.excerpt}
                  </p>
                )}
                
                <div className="flex items-center justify-between">
                  <div className="flex items-center text-gray-500 text-sm">
                    <span>Published on {formatDate(featuredBlog.created_at)}</span>
                  </div>
                  
                  <a
                    href="/blog"
                    className="inline-flex items-center px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-semibold rounded-lg hover:from-indigo-700 hover:to-purple-700 transition-all duration-200 transform hover:scale-105 shadow-lg"
                  >
                    Read More
                    <ArrowRight className="w-4 h-4 ml-2" />
                  </a>
                </div>
              </div>
            </div>
            
            <div className="text-center mt-8">
              <a
                href="/blog"
                className="text-indigo-600 hover:text-indigo-700 font-medium transition-colors"
              >
                View all articles →
              </a>
            </div>
          </div>
        </section>
      ) : (
        <section className="py-16 bg-gradient-to-br from-indigo-50 to-purple-50">
          <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
            <h2 className="text-3xl sm:text-4xl font-bold text-gray-900 mb-4">
              Latest from <span className="bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">Our Blog</span>
            </h2>
            <p className="text-gray-600 mb-8">
              Stay updated with productivity tips, feature updates, and success stories
            </p>
            <a
              href="/blog"
              className="inline-flex items-center px-6 py-3 bg-gradient-to-r from-indigo-600 to-purple-600 text-white font-semibold rounded-lg hover:from-indigo-700 hover:to-purple-700 transition-all duration-200 transform hover:scale-105 shadow-lg"
            >
              Visit Our Blog
              <ArrowRight className="w-4 h-4 ml-2" />
            </a>
          </div>
        </section>
      )}

      {/* FAQ Section */}
      <section className="py-24 bg-white">
        <div className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center mb-16">
            <h2 className="text-4xl sm:text-5xl font-bold text-gray-900 mb-6">
              Frequently Asked <span className="bg-gradient-to-r from-indigo-600 to-purple-600 bg-clip-text text-transparent">Questions</span>
            </h2>
          </div>

          <div className="space-y-6">
            <FAQItem 
              question="What is TaskChime?" 
              answer="TaskChime is an AI-powered task and follow-up reminder app designed for individuals, teams, and small businesses. It helps you organize tasks, automate follow-ups, and stay on top of deadlines — all in one place."
            />
            <FAQItem 
              question="How does TaskChime automate follow-ups?" 
              answer="TaskChime uses smart automation to send follow-up reminders via email, mobile, and web notifications based on due dates, task dependencies, or inactivity — so you never miss an important follow-up again."
            />
            <FAQItem 
              question="Who should use TaskChime?" 
              answer="TaskChime is perfect for freelancers, entrepreneurs, small businesses, remote teams, students, parents, and anyone who wants to stay productive and organized with automated task follow-ups."
            />
            <FAQItem 
              question="Is TaskChime free to use?" 
              answer="TaskChime offers a generous free plan with 2 workspaces, 5 members per workspace, and 3 tasks per workspace. For advanced features like unlimited workspaces and members, upgrade to our Pro or Premium plans."
            />
            <FAQItem 
              question="How is TaskChime different from Asana or Trello?" 
              answer="Unlike Asana or Trello which charge per user, TaskChime charges per workspace (Pro) or offers a flat rate (Premium). Add team members freely without worrying about costs scaling out of control."
            />
            <FAQItem 
              question="Can I use TaskChime for team collaboration?" 
              answer="Yes! TaskChime offers shared workspaces, task assignments, and smart reminders for teams. You can easily create workspaces, assign tasks, and automate follow-ups for better collaboration."
            />
            <FAQItem 
              question="What platforms is TaskChime available on?" 
              answer="TaskChime is a web-based app, fully optimized for mobile and desktop. You can access it from any browser, and we'll soon launch Android and iOS apps to keep you productive on the go."
            />
            <FAQItem 
              question="Does TaskChime handle recurring tasks and reminders?" 
              answer="Yes. You can set up recurring tasks with repeat follow-ups — ideal for daily check-ins, weekly reports, or monthly goals."
            />
          </div>
        </div>
      </section>
      {/* Final CTA Section */}
      <section className="py-20 bg-gradient-to-br from-indigo-600 via-purple-600 to-indigo-800 text-white relative overflow-hidden">
        <div className="absolute inset-0 bg-grid-pattern opacity-10"></div>
        <div className="relative max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <h2 className="text-4xl md:text-5xl font-bold mb-6">
            Scale Without Paying More Per Seat
          </h2>
          <p className="text-xl md:text-2xl mb-8 opacity-90 leading-relaxed">
            Join thousands of SMB teams who've ditched per-user pricing for TaskChime's workspace-based approach
          </p>
          
          <div className="flex flex-col sm:flex-row gap-4 justify-center items-center">
            <button 
              onClick={() => isLoggedIn ? navigate('/dashboard') : setShowLoginModal(true)}
              className="group bg-white text-indigo-600 hover:text-indigo-700 px-8 py-4 rounded-xl text-lg font-semibold transition-all duration-300 transform hover:scale-105 hover:shadow-2xl flex items-center gap-2"
            >
              {isLoggedIn ? 'Go to Dashboard' : 'Start Free'}
              <ArrowRight className="w-5 h-5 group-hover:translate-x-1 transition-transform" />
            </button>
            
            <button 
              onClick={() => scrollToSection('pricing-slider')}
              className="group border-2 border-white text-white hover:bg-white hover:text-indigo-600 px-8 py-4 rounded-xl text-lg font-semibold transition-all duration-300 flex items-center gap-2"
            >
              Compare Pricing Advantage
              <BarChart3 className="w-5 h-5 group-hover:scale-110 transition-transform" />
            </button>
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="py-12 bg-gray-900 text-white">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="grid md:grid-cols-4 gap-8">
            <div className="col-span-2">
              <div className="flex items-center space-x-2 mb-4">
                {logoUrl && logoUrl.trim() ? (
                  <img src={logoUrl} alt="TaskChime Logo" className="w-10 h-10 sm:w-12 sm:h-12 rounded-lg object-cover" />
                ) : (
                  <div className="w-10 h-10 sm:w-12 sm:h-12 bg-gradient-to-br from-indigo-500 to-purple-600 rounded-lg flex items-center justify-center">
                    <Bell className="w-6 h-6 sm:w-7 sm:h-7 text-white" />
                  </div>
                )}
                <span className="text-2xl font-bold bg-gradient-to-r from-indigo-400 to-purple-400 bg-clip-text text-transparent">TaskChime</span>
              </div>
              <p className="text-gray-400 mb-4 leading-relaxed">
                Professional follow-up automation for everyone. Built for productivity and life management.
              </p>
              <div className="text-sm text-gray-400">
                <p><strong>KIWCO</strong></p>
                <p>5th Floor, Horizon Centre</p>
                <p>Gurgaon - 122002, Haryana, India</p>
              </div>
            </div>
            
            <div>
              <h3 className="font-semibold mb-4">Product</h3>
              <ul className="space-y-2 text-gray-400">
                <li><a href="#animate-value-props" className="hover:text-white transition-colors">Features</a></li>
                <li><a href="#animate-pricing" className="hover:text-white transition-colors">Pricing</a></li>
                <li><a href="/case-studies" className="hover:text-white transition-colors">Case Studies</a></li>
                <li><a href="/blog" className="hover:text-white transition-colors">Blog</a></li>
              </ul>
            </div>
            
            <div>
              <h3 className="font-semibold mb-4">Support</h3>
              <ul className="space-y-2 text-gray-400">
                <li><a href="/support" className="hover:text-white transition-colors">Support</a></li>
                <li><a href="mailto:contact@taskchime.com" className="hover:text-white transition-colors">Contact Us</a></li>
                <li><a href="/privacy" className="hover:text-white transition-colors">Privacy Policy</a></li>
                <li><a href="/terms" className="hover:text-white transition-colors">Terms of Service</a></li>
              </ul>
            </div>
          </div>
          
          <div className="border-t border-gray-800 pt-8 mt-8 text-center text-gray-400">
            <p>&copy; 2024 TaskChime. All rights reserved.</p>
          </div>
        </div>
      </footer>

      {/* Login Modal - Exact Copy from Old Homepage */}
      {showLoginModal && (
        <div className="fixed inset-0 bg-black bg-opacity-50 backdrop-blur-sm flex items-center justify-center z-50">
          <div className="fixed top-[50%] left-[50%] translate-x-[-50%] translate-y-[-50%] w-[95vw] max-w-[420px] h-auto max-h-[85vh] rounded-2xl bg-white border-0 shadow-2xl overflow-hidden z-50">
            {/* Gradient Header */}
            <div className="bg-gradient-to-r from-indigo-500 to-purple-500 text-white p-6 flex justify-between items-center flex-shrink-0">
              <h2 className="text-xl font-semibold">Sign in to TaskChime</h2>
              <button 
                onClick={() => {
                  setShowLoginModal(false);
                  setOtpSent(false);
                  setMobileNumber('');
                  setOtp('');
                  setLoginMethod('google');
                }}
                className="text-white hover:text-gray-200 p-2 rounded-lg hover:bg-white/20 transition-colors"
              >
                <X className="w-5 h-5" />
              </button>
            </div>
            
            {/* Scrollable Content */}
            <div className="flex-1 overflow-y-auto p-6 space-y-6 min-h-0">

            <div className="space-y-4">
              {/* Login Method Tabs */}
              <div className="flex space-x-2 bg-gray-100 rounded-xl p-1">
                <button
                  onClick={() => setLoginMethod('mobile')}
                  className={`flex-1 py-3 px-4 rounded-lg text-sm font-medium transition-all duration-200 ${
                    loginMethod === 'mobile'
                      ? 'bg-indigo-600 text-white shadow-md'
                      : 'text-gray-600 hover:text-gray-800 hover:bg-white'
                  }`}
                >
                  Mobile OTP
                </button>
                {googleClientId && (
                  <button
                    onClick={() => setLoginMethod('google')}
                    className={`flex-1 py-3 px-4 rounded-lg text-sm font-medium transition-all duration-200 ${
                      loginMethod === 'google'
                        ? 'bg-indigo-600 text-white shadow-md'
                        : 'text-gray-600 hover:text-gray-800 hover:bg-white'
                    }`}
                  >
                    Google
                  </button>
                )}
              </div>

              {/* Mobile OTP Login */}
              {loginMethod === 'mobile' && (
                <div className="space-y-4">
                  {!otpSent ? (
                    <>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">
                          Mobile Number
                        </label>
                        <div className="mb-2 p-2 bg-blue-50 border border-blue-200 rounded text-xs text-blue-700">
                          <strong>Test:</strong> Use mobile 19862019 with OTP 198620 for demo
                        </div>
                        <input
                          type="tel"
                          value={mobileNumber}
                          onChange={(e) => {
                            const value = e.target.value;
                            // Allow only numbers, spaces, hyphens, parentheses, and plus sign
                            const sanitized = value.replace(/[^0-9\s\-\(\)\+]/g, '');
                            setMobileNumber(sanitized);
                          }}
                          placeholder="+1 (555) 123-4567"
                          maxLength="20"
                          className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-transparent"
                        />
                        {mobileNumber && (
                          <p className="text-xs text-gray-500 mt-1">
                            Digits only: {mobileNumber.replace(/\D/g, '')} 
                            {mobileNumber.replace(/\D/g, '') !== '19862019' && mobileNumber.replace(/\D/g, '').length > 10 && 
                              ` (last 10 digits will be used)`
                            }
                          </p>
                        )}
                      </div>
                      <button
                        onClick={handleSendOTP}
                        disabled={otpLoading}
                        className="w-full bg-indigo-600 hover:bg-indigo-700 text-white py-3 px-4 rounded-xl font-semibold transition-colors disabled:opacity-50"
                      >
                        {otpLoading ? 'Sending...' : 'Send OTP'}
                      </button>
                    </>
                  ) : (
                    <>
                      <div>
                        <label className="block text-sm font-medium text-gray-700 mb-2">
                          Enter OTP sent to {mobileNumber}
                        </label>
                        <input
                          type="text"
                          value={otp}
                          onChange={(e) => setOtp(e.target.value)}
                          placeholder="123456"
                          maxLength="6"
                          className="w-full px-4 py-3 border border-gray-300 rounded-xl focus:ring-2 focus:ring-indigo-500 focus:border-transparent text-center text-lg tracking-wider"
                        />
                      </div>
                      <div className="flex space-x-3">
                        <button
                          onClick={() => {
                            setOtpSent(false);
                            setOtp('');
                          }}
                          className="flex-1 border-2 border-gray-300 text-gray-700 hover:bg-gray-50 py-3 px-4 rounded-xl font-semibold transition-colors"
                        >
                          Change Number
                        </button>
                        <button
                          onClick={handleVerifyOTP}
                          disabled={otpLoading}
                          className="flex-1 bg-green-600 hover:bg-green-700 text-white py-3 px-4 rounded-xl font-semibold transition-colors disabled:opacity-50"
                        >
                          {otpLoading ? 'Verifying...' : 'Verify OTP'}
                        </button>
                      </div>
                      <button
                        onClick={handleSendOTP}
                        className="w-full text-sm text-indigo-600 hover:text-indigo-700 font-medium py-2 hover:bg-indigo-50 rounded-lg transition-colors"
                      >
                        Resend OTP
                      </button>
                    </>
                  )}
                </div>
              )}

              {/* Google Login */}
              {loginMethod === 'google' && (
                <div className="space-y-4">
                  <p className="text-sm text-gray-600 text-center">
                    Sign in with your Google account
                  </p>
                  <button
                    onClick={handleGoogleLogin}
                    className="w-full bg-white border-2 border-gray-200 text-gray-700 hover:bg-gray-50 hover:border-gray-300 flex items-center justify-center py-3 rounded-xl transition-all duration-200"
                  >
                    <svg className="w-5 h-5 mr-2" viewBox="0 0 24 24">
                      <path fill="#4285f4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/>
                      <path fill="#34a853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/>
                      <path fill="#fbbc05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l2.85-2.22.81-.62z"/>
                      <path fill="#ea4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/>
                    </svg>
                    Continue with Google
                  </button>
                </div>
              )}
            </div>
            
            {/* Test Link for First Time Setup */}
            <div className="mt-6 pt-4 border-t border-gray-200">
              <p className="text-xs text-gray-500 text-center mb-2">For Testing:</p>
              <button
                onClick={() => {
                  setShowLoginModal(false);
                  navigate('/first-time-setup');
                }}
                className="w-full text-xs text-indigo-600 hover:text-indigo-700 font-medium py-2 hover:bg-indigo-50 rounded-lg transition-colors"
              >
                🧪 Test First-Time Setup Page
              </button>
            </div>
            </div>
          </div>
        </div>
      )}

      {/* Custom Styles with Micro Animations */}
      <style>{`
        @keyframes expand-line {
          from { transform: scaleX(0); }
          to { transform: scaleX(1); }
        }
        
        @keyframes fadeInUp {
          from { 
            opacity: 0;
            transform: translateY(20px);
          }
          to { 
            opacity: 1;
            transform: translateY(0);
          }
        }
        
        @keyframes fadeIn {
          from { opacity: 0; }
          to { opacity: 1; }
        }
        
        @keyframes float {
          0%, 100% { transform: translateY(0px); }
          50% { transform: translateY(-10px); }
        }
        
        @keyframes shimmer {
          0% { background-position: -200px 0; }
          100% { background-position: calc(200px + 100%) 0; }
        }
        
        .animate-expand-line {
          animation: expand-line 2s ease-in-out infinite alternate;
        }
        
        .animate-fadeInUp {
          animation: fadeInUp 0.8s ease-out forwards;
        }
        
        .animate-fadeIn {
          animation: fadeIn 1s ease-out;
        }
        
        .animate-float {
          animation: float 3s ease-in-out infinite;
        }
        
        .animate-shimmer {
          background: linear-gradient(90deg, transparent, rgba(255,255,255,0.4), transparent);
          background-size: 200px 100%;
          animation: shimmer 2s infinite;
        }
        
        .bg-grid-pattern {
          background-image: radial-gradient(circle, rgba(255,255,255,0.1) 1px, transparent 1px);
          background-size: 20px 20px;
        }
        
        .slider::-webkit-slider-thumb {
          appearance: none;
          width: 24px;
          height: 24px;
          border-radius: 50%;
          background: #4F46E5;
          cursor: pointer;
          box-shadow: 0 4px 8px rgba(79, 70, 229, 0.3);
          transition: all 0.2s ease;
        }
        
        .slider::-webkit-slider-thumb:hover {
          transform: scale(1.1);
          box-shadow: 0 6px 12px rgba(79, 70, 229, 0.4);
        }
        
        .slider::-moz-range-thumb {
          width: 24px;
          height: 24px;
          border-radius: 50%;
          background: #4F46E5;
          cursor: pointer;
          border: none;
          box-shadow: 0 4px 8px rgba(79, 70, 229, 0.3);
          transition: all 0.2s ease;
        }
        
        .slider::-moz-range-thumb:hover {
          transform: scale(1.1);
          box-shadow: 0 6px 12px rgba(79, 70, 229, 0.4);
        }
        
        /* Pulse effect for conversion elements */
        .conversion-pulse {
          animation: pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite;
        }
        
        @keyframes pulse {
          0%, 100% {
            opacity: 1;
          }
          50% {
            opacity: .7;
          }
        }
        
        /* Gradient text effect */
        .gradient-text {
          background: linear-gradient(90deg, #4F46E5, #7C3AED, #EC4899);
          background-size: 200% 200%;
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
          animation: gradient-shift 3s ease-in-out infinite;
        }
        
        @keyframes gradient-shift {
          0%, 100% { background-position: 0% 50%; }
          50% { background-position: 100% 50%; }
        }
        
        /* Hover effects for cards */
        .card-hover {
          transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        }
        
        .card-hover:hover {
          transform: translateY(-8px) scale(1.02);
          box-shadow: 0 25px 50px -12px rgba(0, 0, 0, 0.25);
        }
      `}</style>
    </div>
  );
};

export default NewHomepage;