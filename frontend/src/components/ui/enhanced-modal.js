import React from 'react';
import { Dialog, DialogDescription, DialogHeader, DialogTitle, DialogPortal, DialogOverlay } from './dialog';
import * as DialogPrimitive from '@radix-ui/react-dialog';
import { Button } from './button';
import { X, CheckCircle, AlertTriangle, Info, Crown, Users, Calendar, Settings, Zap } from 'lucide-react';
import { cn } from '../../lib/utils';

// Custom DialogContent without default close button
const CustomDialogContent = React.forwardRef(({ className, children, ...props }, ref) => (
  <DialogPortal>
    <DialogOverlay />
    <DialogPrimitive.Content
      ref={ref}
      className={cn(
        "fixed left-[50%] top-[50%] z-50 grid w-full max-w-lg translate-x-[-50%] translate-y-[-50%] gap-4 border bg-background shadow-lg duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95 data-[state=closed]:slide-out-to-left-1/2 data-[state=closed]:slide-out-to-top-[48%] data-[state=open]:slide-in-from-left-1/2 data-[state=open]:slide-in-from-top-[48%]",
        className
      )}
      {...props}>
      {children}
      {/* No default close button here */}
    </DialogPrimitive.Content>
  </DialogPortal>
))
CustomDialogContent.displayName = 'CustomDialogContent';

// Modal size variants
const MODAL_SIZES = {
  sm: 'w-[90vw] max-w-md',
  md: 'w-[95vw] max-w-2xl',
  lg: 'w-[95vw] max-w-4xl',
  xl: 'w-[95vw] max-w-6xl',
  full: 'w-[98vw] max-w-7xl'
};

// Modal type configurations with brand colors
const MODAL_TYPES = {
  default: {
    gradient: 'from-gray-50 to-gray-100',
    iconBg: 'bg-gray-500',
    borderColor: 'border-gray-200',
    icon: Settings
  },
  primary: {
    gradient: 'from-indigo-50 to-blue-50',
    iconBg: 'bg-gradient-to-r from-indigo-500 to-blue-600',
    borderColor: 'border-indigo-200',
    icon: Settings
  },
  success: {
    gradient: 'from-green-50 to-emerald-50',
    iconBg: 'bg-gradient-to-r from-green-500 to-emerald-600',
    borderColor: 'border-green-200',
    icon: CheckCircle
  },
  warning: {
    gradient: 'from-yellow-50 to-orange-50',
    iconBg: 'bg-gradient-to-r from-yellow-500 to-orange-600',
    borderColor: 'border-yellow-200',
    icon: AlertTriangle
  },
  danger: {
    gradient: 'from-red-50 to-pink-50',
    iconBg: 'bg-gradient-to-r from-red-500 to-pink-600',
    borderColor: 'border-red-200',
    icon: AlertTriangle
  },
  info: {
    gradient: 'from-blue-50 to-cyan-50',
    iconBg: 'bg-gradient-to-r from-blue-500 to-cyan-600',
    borderColor: 'border-blue-200',
    icon: Info
  },
  premium: {
    gradient: 'from-purple-50 to-pink-50',
    iconBg: 'bg-gradient-to-r from-purple-500 to-pink-600',
    borderColor: 'border-purple-200',
    icon: Crown
  },
  assignment: {
    gradient: 'from-purple-50 to-pink-50',
    iconBg: 'bg-gradient-to-r from-purple-500 to-pink-600',
    borderColor: 'border-purple-200',
    icon: Users
  },
  reminder: {
    gradient: 'from-yellow-50 to-orange-50',
    iconBg: 'bg-gradient-to-r from-yellow-500 to-orange-600',
    borderColor: 'border-yellow-200',
    icon: AlertTriangle
  },
  calendar: {
    gradient: 'from-blue-50 to-indigo-50',
    iconBg: 'bg-gradient-to-r from-blue-500 to-indigo-600',
    borderColor: 'border-blue-200',
    icon: Calendar
  }
};

// Enhanced Modal Component
const EnhancedModal = ({
  // Basic props
  isOpen,
  onClose,
  title,
  description,
  children,
  
  // Styling props
  size = 'md',
  type = 'default',
  customIcon,
  showProgress = false,
  progressStep = 1,
  totalSteps = 1,
  
  // Action props
  primaryAction,
  secondaryAction,
  showSecurityMessage = false,
  
  // Layout props
  headerClassName = '',
  contentClassName = '',
  footerClassName = '',
  
  // Behavior props
  closable = true,
  closeOnOverlayClick = true,
  ...props
}) => {
  const modalConfig = MODAL_TYPES[type] || MODAL_TYPES.default;
  const IconComponent = customIcon || modalConfig.icon;

  return (
    <Dialog 
      open={isOpen} 
      onOpenChange={closable ? onClose : undefined}
      {...props}
    >
      <CustomDialogContent 
        className={`
          ${MODAL_SIZES[size]} 
          max-h-[95vh] 
          overflow-hidden 
          bg-gradient-to-br ${modalConfig.gradient} 
          border-0 
          shadow-2xl 
          mx-auto
          ${contentClassName}
        `}
        onPointerDownOutside={closeOnOverlayClick ? undefined : (e) => e.preventDefault()}
      >
        {/* Enhanced Header */}
        <DialogHeader className={`pb-6 border-b ${modalConfig.borderColor} ${headerClassName}`}>
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-3">
              {/* Icon */}
              <div className={`w-10 h-10 ${modalConfig.iconBg} rounded-lg flex items-center justify-center shadow-lg`}>
                <IconComponent className="w-5 h-5 text-white" />
              </div>
              
              {/* Title and Description */}
              <div>
                <DialogTitle className="text-2xl font-bold text-gray-900">
                  {title}
                </DialogTitle>
                {description && (
                  <DialogDescription className="text-gray-600 mt-1">
                    {description}
                  </DialogDescription>
                )}
              </div>
            </div>
            
            {/* Progress Indicator and Close Button */}
            <div className="flex items-center space-x-4">
              {/* Progress Indicator */}
              {showProgress && totalSteps > 1 && (
                <div className="flex items-center space-x-2">
                  <div className="flex items-center space-x-1">
                    {[...Array(totalSteps)].map((_, index) => (
                      <div
                        key={index}
                        className={`w-2 h-2 rounded-full ${
                          index < progressStep ? modalConfig.iconBg.replace('bg-gradient-to-r', 'bg') : 'bg-gray-300'
                        }`}
                      />
                    ))}
                  </div>
                  <span className="text-xs text-gray-500">
                    Step {progressStep} of {totalSteps}
                  </span>
                </div>
              )}
              
              {/* Close Button */}
              {closable && (
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={onClose}
                  className="h-8 w-8 p-0 hover:bg-gray-200 rounded-full"
                >
                  <X className="w-4 h-4" />
                </Button>
              )}
            </div>
          </div>
        </DialogHeader>
        
        {/* Content */}
        <div className="flex-1 overflow-y-auto py-6">
          {children}
        </div>
        
        {/* Enhanced Footer */}
        {(primaryAction || secondaryAction || showSecurityMessage) && (
          <div className={`
            flex items-center justify-between 
            pt-6 border-t ${modalConfig.borderColor} 
            bg-gray-50 -mx-6 -mb-6 px-6 py-4 
            rounded-b-xl
            ${footerClassName}
          `}>
            {/* Security Message */}
            {showSecurityMessage && (
              <div className="flex items-center space-x-2 text-sm text-gray-500">
                <CheckCircle className="w-4 h-4" />
                <span>All data is encrypted and secure</span>
              </div>
            )}
            
            {/* Action Buttons */}
            {(primaryAction || secondaryAction) && (
              <div className="flex space-x-3 ml-auto">
                {secondaryAction && (
                  <Button
                    variant="outline"
                    onClick={secondaryAction.onClick}
                    disabled={secondaryAction.disabled}
                    className="border-gray-300 text-gray-700 hover:bg-gray-100"
                  >
                    {secondaryAction.icon && (
                      <secondaryAction.icon className="w-4 h-4 mr-2" />
                    )}
                    {secondaryAction.label}
                  </Button>
                )}
                
                {primaryAction && (
                  <Button
                    onClick={primaryAction.onClick}
                    disabled={primaryAction.disabled}
                    className={`
                      ${modalConfig.iconBg} 
                      hover:opacity-90 
                      text-white 
                      shadow-lg
                      ${primaryAction.className || ''}
                    `}
                  >
                    {primaryAction.icon && (
                      <primaryAction.icon className="w-4 h-4 mr-2" />
                    )}
                    {primaryAction.label}
                  </Button>
                )}
              </div>
            )}
          </div>
        )}
      </CustomDialogContent>
    </Dialog>
  );
};

// Confirmation Modal Preset
const ConfirmationModal = ({
  isOpen,
  onClose,
  onConfirm,
  title,
  description,
  confirmText = 'Confirm',
  cancelText = 'Cancel',
  type = 'warning',
  confirmIcon,
  loading = false,
  ...props
}) => {
  return (
    <EnhancedModal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description={description}
      type={type}
      size="sm"
      primaryAction={{
        label: confirmText,
        onClick: onConfirm,
        disabled: loading,
        icon: confirmIcon
      }}
      secondaryAction={{
        label: cancelText,
        onClick: onClose,
        disabled: loading
      }}
      closable={!loading}
      {...props}
    >
      {/* Additional content can be passed as children */}
    </EnhancedModal>
  );
};

// Form Modal Preset
const FormModal = ({
  isOpen,
  onClose,
  onSubmit,
  title,
  description,
  submitText = 'Save',
  cancelText = 'Cancel',
  type = 'primary',
  loading = false,
  formValid = true,
  children,
  ...props
}) => {
  return (
    <EnhancedModal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description={description}
      type={type}
      primaryAction={{
        label: loading ? 'Saving...' : submitText,
        onClick: onSubmit,
        disabled: loading || !formValid
      }}
      secondaryAction={{
        label: cancelText,
        onClick: onClose,
        disabled: loading
      }}
      showSecurityMessage={true}
      closable={!loading}
      {...props}
    >
      {children}
    </EnhancedModal>
  );
};

// Info Modal Preset
const InfoModal = ({
  isOpen,
  onClose,
  title,
  description,
  actionText = 'Got it',
  type = 'info',
  children,
  ...props
}) => {
  return (
    <EnhancedModal
      isOpen={isOpen}
      onClose={onClose}
      title={title}
      description={description}
      type={type}
      size="sm"
      primaryAction={{
        label: actionText,
        onClick: onClose
      }}
      {...props}
    >
      {children}
    </EnhancedModal>
  );
};

// Export all components
export {
  EnhancedModal,
  ConfirmationModal,
  FormModal,
  InfoModal,
  MODAL_SIZES,
  MODAL_TYPES
};

export default EnhancedModal;